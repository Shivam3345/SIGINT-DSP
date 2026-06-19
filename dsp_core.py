"""

PIPELINE:
    1. generate_clean_signal()   -> sum of pure sinusoids (the "targets")
    2. add_noise()                -> corrupt with Additive White Gaussian Noise (AWGN)
    3. compute_fft()               -> Fast Fourier Transform -> frequency spectrum
    4. detect_peaks()              -> find dominant frequencies in the spectrum
    5. filter_threshold() / filter_bandpass()
                                    -> isolate target frequencies, suppress noise
    6. reconstruct via Inverse FFT -> get the cleaned time-domain signal back

Every function here is pure (no side effects, no global state) so it can be
unit-tested and called independently from the Flask API layer.
"""

import numpy as np
from scipy.signal import find_peaks


# ----------------------------------------------------------------------
# 1. SIGNAL GENERATION
# ----------------------------------------------------------------------
def generate_clean_signal(frequencies, amplitudes, duration, sample_rate):
    """
    Build a clean multi-tone signal: a sum of pure sine waves.

    This models multiple "targets" transmitting at different frequencies
    simultaneously (e.g. several drones, or a radar return + a jammer tone).

    Parameters
    ----------
    frequencies : list[float]   Hz, e.g. [50, 120, 300]
    amplitudes  : list[float]   relative strength of each tone, e.g. [1.0, 0.6, 0.8]
    duration    : float         seconds of signal to generate
    sample_rate : float         samples per second (Hz). Must be > 2 * max(frequencies)
                                 (Nyquist–Shannon sampling theorem) or you get aliasing.

    Returns
    -------
    t : np.ndarray  time axis, shape (N,)
    x : np.ndarray  clean signal, shape (N,)
    """
    if len(frequencies) != len(amplitudes):
        raise ValueError("frequencies and amplitudes must be the same length")

    n_samples = int(duration * sample_rate)
   
    t = np.linspace(0, duration, n_samples, endpoint=False)

    x = np.zeros(n_samples)
    for f, a in zip(frequencies, amplitudes):
        
        x += a * np.sin(2 * np.pi * f * t)

    return t, x


# ----------------------------------------------------------------------
# 2. NOISE INJECTION
# ----------------------------------------------------------------------
def add_noise(x, noise_std):
    """
    Add Additive White Gaussian Noise (AWGN) to the clean signal.

    ----------
    x         : np.ndarray  clean signal
    noise_std : float       standard deviation (sigma) of the Gaussian noise.
                             0 = no noise. Higher = signal more buried in static.

    Returns
    -------
    noisy_x : np.ndarray, same shape as x
    """
    noise = np.random.normal(loc=0.0, scale=noise_std, size=x.shape)
    return x + noise


# ----------------------------------------------------------------------
# 3. FFT - move from time domain to frequency domain and fft -> O(nlogn) while dft = O(n^2)
# ----------------------------------------------------------------------
def compute_fft(x, sample_rate):
    """


    Parameters
    ----------
    x           : np.ndarray  real-valued time-domain signal
    sample_rate : float       Hz

    Returns
    -------
    freqs     : np.ndarray  frequency bins (Hz), one-sided
    magnitude : np.ndarray  |FFT| amplitude at each bin, normalized by N
    fft_full  : np.ndarray  the raw complex FFT output (needed later for
                             inverse-FFT reconstruction — filtering must
                             happen on this, not on the magnitude array,
                             because magnitude discards phase information)
    """
    n = len(x)
    fft_full = np.fft.fft(x)        
    freqs_full = np.fft.fftfreq(n, d=1.0 / sample_rate)  # bin -> Hz mapping


    half = n // 2
    freqs = freqs_full[:half]
    # magnitude scaling: 2/N compensates for (a) energy split across +/- freq
  
    magnitude = (2.0 / n) * np.abs(fft_full[:half])

    return freqs, magnitude, fft_full


# ----------------------------------------------------------------------
# 4. PEAK DETECTION - find the "targets" hiding in the noise floor
# ----------------------------------------------------------------------
def detect_peaks(freqs, magnitude, n_targets=None, prominence_ratio=0.15):
    """
    Identify dominant frequency peaks in the spectrum = detected targets.

    Uses scipy.signal.find_peaks with a prominence threshold: a peak must
    rise a certain amount above its surrounding noise floor to count as
    a real signal, not a random noise fluctuation. This is the same idea
    as a CFAR (Constant False Alarm Rate) detector used in real radar
    systems, simplified for a teaching dashboard.

    Parameters
    ----------
    freqs            : np.ndarray  from compute_fft
    magnitude        : np.ndarray  from compute_fft
    n_targets        : int or None  if given, return only the top-N peaks
                                     by magnitude (use when you know how
                                     many targets to expect)
    prominence_ratio : float        peak must be prominent by at least this
                                     fraction of the spectrum's max magnitude

    Returns
    -------
    peak_freqs : np.ndarray  frequencies (Hz) of detected peaks, sorted by magnitude desc
    peak_mags  : np.ndarray  magnitudes at those peaks
    """
    if magnitude.max() == 0:
        return np.array([]), np.array([])

    min_prominence = prominence_ratio * magnitude.max()
    peak_indices, _ = find_peaks(magnitude, prominence=min_prominence)

    peak_freqs = freqs[peak_indices]
    peak_mags = magnitude[peak_indices]

    # sort by strength, strongest first
    order = np.argsort(peak_mags)[::-1]
    peak_freqs, peak_mags = peak_freqs[order], peak_mags[order]

    if n_targets is not None:
        peak_freqs = peak_freqs[:n_targets]
        peak_mags = peak_mags[:n_targets]

    return peak_freqs, peak_mags


# ----------------------------------------------------------------------
# 5a. FILTER METHOD 1 - Hard magnitude threshold
# ----------------------------------------------------------------------
def filter_threshold(fft_full, magnitude_full_scale, threshold_ratio=0.15):
    """
    Zero out every FFT bin whose magnitude is below a fraction of the
    spectrum's peak magnitude. Simplest possible "denoising": assume
    noise energy is spread thin across many bins, while real signal
    energy is concentrated in a few tall spikes.

    Pros: trivial to implement and explain.
    Cons: a single global threshold can't adapt - it may clip weak-but-real
    targets, or leave noise bins near a strong target untouched ("skirts").

    Parameters
    ----------
    fft_full              : np.ndarray  complex, full (two-sided) FFT output
    magnitude_full_scale  : np.ndarray  |fft_full|, same length, for threshold comparison
    threshold_ratio        : float       fraction of max magnitude to use as cutoff

    Returns
    -------
    fft_filtered : np.ndarray  complex, same shape as fft_full, with weak bins zeroed
    """
    cutoff = threshold_ratio * magnitude_full_scale.max()
    mask = magnitude_full_scale >= cutoff
    return fft_full * mask  # applied vectorised masking instead of newbie if-else (because hardware processors can't handle real-time data streams
    #if they have to run conditional branches on every single data sample.)


# ----------------------------------------------------------------------
# 5b. FILTER METHOD 2 - Bandpass around detected peaks
# ----------------------------------------------------------------------
def filter_bandpass(fft_full, sample_rate, peak_freqs, bandwidth_hz=5.0):
    """
    Keep only narrow frequency bands AROUND each detected peak (target),
    and zero everything else - including noise sitting near the peaks
    that filter_threshold() would have let through.

    This mirrors a real bandpass filter bank in a radar receiver: you
    know (from peak detection) roughly where each target's energy is
    concentrated, so you carve out a window around each one and discard
    the rest of the spectrum entirely.

    Pros: much better noise rejection right next to real signals.
    Cons: needs accurate peak detection first; too narrow a band can
    distort the reconstructed waveform (loses sidebands), too wide
    lets noise back in.

    Parameters
    ----------
    fft_full     : np.ndarray  complex, full (two-sided) FFT output
    sample_rate  : float       Hz
    peak_freqs   : np.ndarray  center frequencies (Hz) to keep, e.g. from detect_peaks()
    bandwidth_hz : float       half-width of the pass-band around each peak

    Returns
    -------
    fft_filtered : np.ndarray  complex, same shape as fft_full
    """
    n = len(fft_full)
    freqs_full = np.fft.fftfreq(n, d=1.0 / sample_rate)
    mask = np.zeros(n, dtype=bool)

    for pf in peak_freqs:
        # keep both +pf and -pf (real signals are conjugate-symmetric;
        # zeroing only the positive side would corrupt the inverse FFT)
        band = (np.abs(np.abs(freqs_full) - abs(pf)) <= bandwidth_hz)
        mask |= band     # mask = mask | band 

    return fft_full * mask


# ----------------------------------------------------------------------
# 6. RECONSTRUCTION - back to time domain
# ----------------------------------------------------------------------
def reconstruct_signal(fft_filtered):
    """
    Inverse FFT to recover the cleaned time-domain waveform.

    We take .real because floating-point round-off in the forward/inverse
    FFT pair leaves a residual imaginary part of order 1e-15 even for a
    perfectly real-valued original signal - that's numerical noise, not
    a real imaginary component, so discarding it is correct, not lossy.

    Parameters
    ----------
    fft_filtered : np.ndarray  complex, filtered spectrum (two-sided)

    Returns
    -------
    x_clean : np.ndarray  real-valued reconstructed signal
    """
    return np.fft.ifft(fft_filtered).real


# ----------------------------------------------------------------------
# Convenience: run the full pipeline in one call (used by the Flask API)
# ----------------------------------------------------------------------
def run_pipeline(frequencies, amplitudes, duration, sample_rate, noise_std,
                  filter_mode="both", bandwidth_hz=5.0, threshold_ratio=0.15,
                  custom_signal=None):
    """
    Execute the entire generate -> noise -> FFT -> detect -> filter ->
    reconstruct pipeline and return every intermediate stage, so the
    frontend can plot each step.

    If custom_signal is provided (np.ndarray), it is used INSTEAD of
    synthetic generation for the "clean" signal (e.g. user-uploaded data).
    In that case `frequencies`/`amplitudes` are ignored for generation
    but sample_rate is still required to interpret the data correctly.
    """
    if custom_signal is not None:
        x_clean = np.asarray(custom_signal, dtype=float)
        n_samples = len(x_clean)
        t = np.arange(n_samples) / sample_rate
    else:
        t, x_clean = generate_clean_signal(frequencies, amplitudes, duration, sample_rate)

    x_noisy = add_noise(x_clean, noise_std)

    freqs, magnitude, fft_full = compute_fft(x_noisy, sample_rate)

    n_expected_targets = len(frequencies) if custom_signal is None else None
    peak_freqs, peak_mags = detect_peaks(freqs, magnitude, n_targets=n_expected_targets)

    n = len(x_noisy)
    freqs_full = np.fft.fftfreq(n, d=1.0 / sample_rate)
    magnitude_full = np.abs(fft_full) * (2.0 / n)

    result = {
        "t": t.tolist(),
        "x_clean": x_clean.tolist(),
        "x_noisy": x_noisy.tolist(),
        "freqs": freqs.tolist(),
        "magnitude": magnitude.tolist(),
        "peak_freqs": peak_freqs.tolist(),
        "peak_mags": peak_mags.tolist(),
    }

    if filter_mode in ("threshold", "both"):
        fft_thresh = filter_threshold(fft_full, magnitude_full, threshold_ratio)
        result["x_filtered_threshold"] = reconstruct_signal(fft_thresh).tolist()

    if filter_mode in ("bandpass", "both"):
        fft_bp = filter_bandpass(fft_full, sample_rate, peak_freqs, bandwidth_hz)
        result["x_filtered_bandpass"] = reconstruct_signal(fft_bp).tolist()

    return result
