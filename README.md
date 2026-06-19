# SIGINT-DSP: Signal Intelligence & Fourier Analysis Dashboard

## Demo

![Dashboard](screenshots/dashboard.png)

![FFT Detection](screenshots/fft_detection.png)

A web-based DSP demo that generates multi-tone signals, corrupts them with noise,
and recovers them using FFT-based filtering — modeling the core problem in radar
and comms signal processing: pulling a real target signal out of the noise floor.

## Architecture

```
sigint_dashboardb/
├── dsp_core.py        <- All the actual signal-processing math (BRAIN)
├── app.py              <- Flask API that wraps dsp_core and serves the frontend
├── static/index.html   <- Single-file frontend (HTML/CSS/JS + Plotly.js)
└── README.md
```

Why this split: `dsp_core.py` has **zero** Flask/web dependencies — every function
takes plain NumPy arrays and returns plain NumPy arrays. This means you can:
- unit test the DSP logic directly without spinning up a server
- defend each function in an interview by running it in isolation
- swap the frontend (e.g. for a CLI or Jupyter notebook) without touching the math

## Requirements

```bash
pip install flask numpy scipy

```

## The pipeline, end to end

**1. Signal generation** (`generate_clean_signal`)
Build a sum of pure sine waves: `x(t) = Σ A_i · sin(2π f_i t)`. Each term models
one "target" transmitting at its own frequency — this is the multi-target radar
scenario (several drones, or a true return + a jammer).

**2. Noise injection** (`add_noise`)
Add Additive White Gaussian Noise (AWGN) — zero-mean Gaussian samples added
independently to every point. "White" means flat power spectral density: equal
expected energy at every frequency. This is the standard textbook model for
thermal/atmospheric/electronic noise, which is why it's the right choice here
rather than something exotic.

**3. FFT** (`compute_fft`)
The Fast Fourier Transform converts the time-domain signal into the frequency
domain. The brute-force Discrete Fourier Transform is O(N²); the Cooley-Tukey
FFT algorithm achieves O(N log N) by recursively splitting the computation —
this is *the* reason real-time spectral analysis is feasible on embedded
hardware at all. Because the input is real-valued, the spectrum is
conjugate-symmetric, so we discard the negative-frequency half (one-sided
spectrum) — it carries no extra information.

**4. Peak detection** (`detect_peaks`)
Uses `scipy.signal.find_peaks` with a **prominence** threshold: a candidate
peak must rise a minimum amount above its local surroundings to count as a
real target rather than a random noise fluctuation. This is a simplified
version of the CFAR (Constant False Alarm Rate) detection logic used in real
radar receivers — real CFAR adapts its threshold locally across the spectrum,
this demo uses one global threshold for clarity. **Be ready to explain this
simplification if asked.**

**5. Filtering — two methods, by design**

- **Hard threshold** (`filter_threshold`): zero out every FFT bin below a
  fraction of the spectrum's peak magnitude. Assumes noise energy is spread
  thin across many bins while signal energy concentrates in a few tall
  spikes. Simple, but a single global cutoff can't adapt locally — it may
  clip weak-but-real targets or leave noise "skirts" right next to a strong
  peak untouched.

- **Bandpass around peaks** (`filter_bandpass`): use the *locations* found in
  step 4, then keep only narrow windows of spectrum around each one,
  discarding everything else — including nearby noise the threshold method
  would have let through. This mirrors a real bandpass filter bank in a radar
  receiver. Trade-off: it depends entirely on peak detection being accurate
  first, and too narrow a band can clip legitimate signal sidebands.

  **Important implementation detail:** the mask must keep both `+f` and `-f`
  for every peak, because a real signal's FFT is conjugate-symmetric. Zeroing
  only the positive-frequency side would corrupt the inverse FFT and produce
  a complex (not real) reconstructed signal.

**6. Reconstruction** (`reconstruct_signal`)
Inverse FFT back to the time domain. We take only the `.real` part because
floating-point round-off leaves a residual imaginary component on the order
of 1e-15 even for a perfectly real original — that's numerical noise, not
information loss.

## Why two types of Filters ? 

- **Why these two filters give different results.** In testing, hard
  threshold often gives *higher* SNR than bandpass for this synthetic case —
  counter-intuitive at first glance, but it's because a global magnitude cut
  removes noise everywhere, including outside any target's band, while a
  fixed-width bandpass can leave noise sitting right inside the kept windows.
  Bandpass earns its value when targets are closely spaced and a global
  threshold would also wipe out a weak real target.

## FUTURE SCOPE
- **What a real system would add that this doesn't:** windowing functions
  (Hann/Hamming) before the FFT to reduce spectral leakage, adaptive/local
  CFAR thresholds instead of one global one, complex (I/Q) baseband signals
  instead of purely real ones, and handling non-stationary signals (frequency
  changing over time) via STFT/spectrograms rather than a single FFT.

## Custom signal input

The dashboard also accepts a pasted/uploaded CSV of raw samples instead of
synthesizing a signal — useful for demonstrating the pipeline on real
recorded data rather than only synthetic examples. The backend treats it as
already-sampled time-domain data at the specified sample rate; it's still run
through the exact same FFT → detect → filter → reconstruct pipeline.
