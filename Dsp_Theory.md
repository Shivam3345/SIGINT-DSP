# SIGINT-DSP: Signal Intelligence & Fourier Analysis Dashboard

## Project Motivation

Modern radar, electronic surveillance, communications intelligence (COMINT), and spectrum-monitoring systems all face the same fundamental challenge:

> Recover meaningful signals buried inside noise, interference, and competing transmissions.

This project demonstrates that core signal-processing pipeline using a simplified but mathematically faithful DSP workflow. A synthetic multi-target signal is generated, corrupted by Additive White Gaussian Noise (AWGN), transformed into the frequency domain using the Fast Fourier Transform (FFT), analyzed for spectral targets, filtered using multiple strategies, and reconstructed back into the time domain.

While intentionally educational in scope, the architecture mirrors the foundational processing stages present in real radar, RF sensing, electronic warfare, and signal intelligence systems.

---

# Signal Processing Pipeline

## 1. Multi-Target Signal Synthesis

The clean signal is modeled as a superposition of sinusoidal components:

x(t) = Σ Aᵢ sin(2πfᵢt)

where:

* fᵢ = target frequency
* Aᵢ = target amplitude

Each sinusoid represents an independent emitter or target. Conceptually this can model:

* Multiple drones
* Multiple radio transmitters
* Desired signals plus interferers
* Target returns mixed with jammers

The resulting waveform exists entirely in the time domain.

---

## 2. Sampling and the Nyquist Constraint

The continuous waveform is sampled into a discrete sequence before digital processing.

The implementation explicitly enforces the Nyquist-Shannon Sampling Theorem:

fₛ > 2fₘₐₓ

where:

* fₛ = sampling frequency
* fₘₐₓ = highest signal frequency

Violating this condition causes aliasing, where high-frequency content folds into lower frequencies and becomes indistinguishable from genuine signals.

This is one of the most fundamental constraints in all digital signal processing systems.

---

## 3. Additive White Gaussian Noise (AWGN)

Noise is modeled using a Gaussian distribution:

n ~ N(0, σ²)

and added directly to the signal:

x_noisy(t) = x(t) + n(t)

This model is widely used because it approximates thermal noise, receiver electronics noise, and many naturally occurring random disturbances.

The noise is:

* Additive → added directly to the signal
* White → equal expected spectral power across frequencies
* Gaussian → follows a normal probability distribution

AWGN serves as the canonical baseline noise model in communication and radar literature.

---

## 4. Fourier Transform and Spectral Decomposition

The central idea behind the FFT can be interpreted geometrically:

Every signal can be represented as a weighted combination of basis waves.

The FFT measures the similarity (correlation) between the observed signal and a collection of sinusoidal basis functions.

Mathematically:

X(f) = ∫ x(t)e^(-j2πft)dt

The complex exponential:

e^(-j2πft)

acts as a compact representation of both sine and cosine basis waves simultaneously.

Each FFT coefficient contains:

* Magnitude → "How much of this frequency exists?"
* Phase → "How is that frequency aligned in time?"

The FFT converts:

Time Domain → Frequency Domain

and enables direct inspection of spectral content.

---

## 5. Spectral Magnitude and Power Spectral Density

Once transformed, the magnitude spectrum is computed:

|X(f)|

The project also explores the intuition behind power estimation:

PSD ∝ |X(f)|²

Squaring the magnitude emphasizes dominant frequencies while suppressing weaker spectral contributions.

This makes strong targets visually distinguishable from low-level background noise and approximates how power is represented in practical RF systems.

---

## 6. Peak Detection

Target frequencies are extracted using spectral peak detection.

Rather than selecting frequencies purely by height, the implementation uses peak prominence.

Prominence measures how strongly a candidate peak stands out relative to its local surroundings.

This is conceptually closer to real detection systems because:

* Noise can occasionally create tall spikes
* Genuine targets typically dominate their neighborhood

The detector therefore estimates likely signal-bearing frequencies rather than simply selecting the tallest bins.

---

# Filtering Approaches

The project implements two independent frequency-domain denoising strategies.

---

## Method A: Hard Spectral Thresholding

A global threshold is applied to FFT magnitudes.

Bins below the threshold are removed:

|X(f)| < T → 0

This method assumes:

* Signal energy is concentrated in a few dominant frequencies
* Noise energy is spread across many bins

Advantages:

* Very aggressive noise suppression
* Often achieves high output SNR

Limitations:

* Weak legitimate targets may be removed
* Global thresholds do not adapt to local spectral conditions

---

## Method B: Peak-Centered Bandpass Filtering

Detected spectral peaks are used as anchors.

For each peak frequency fₚ, only bins inside:

fₚ ± Δf

are retained.

Advantages:

* Preserves signal neighborhoods
* Maintains spectral structures surrounding detected targets
* Better suited for clustered frequency content

Limitations:

* Depends on successful peak detection
* Excessively narrow windows may distort the signal
* Excessively wide windows reintroduce noise

This illustrates the classic signal-processing trade-off between selectivity and preservation.

---

## 7. Inverse FFT Reconstruction

After filtering, the inverse FFT reconstructs the waveform:

Frequency Domain → Time Domain

The recovered waveform can then be compared with the original clean signal to estimate reconstruction quality and filtering effectiveness.

---

# Fourier Insights Demonstrated

The project highlights several important Fourier-domain concepts:

### Spectral Resolution

Frequency resolution is governed by observation time:

Δf ≈ 1 / T

Longer observation windows improve frequency discrimination.

Example:

* 1-second observation → ~1 Hz resolution
* 0.2-second observation → ~5 Hz resolution

This directly affects the ability to separate nearby targets.

---

### Spectral Leakage

Signals whose frequencies do not align perfectly with FFT bins spread energy across neighboring bins.

Rather than appearing as ideal impulses, they produce broadened spectral peaks.

This motivates the use of window functions in practical systems.

---

### Conjugate Symmetry

For real-valued signals:

X(-f) = X*(f)

The negative-frequency spectrum contains mirrored information.

This property is preserved during filtering to ensure valid reconstruction.

---

# Connection to Real Signal Intelligence Systems

This project intentionally focuses on stationary spectral analysis using a single FFT snapshot.

Operational systems extend these ideas substantially.

Examples include:

### Short-Time Fourier Transform (STFT)

For signals whose frequency content changes over time.

Produces spectrograms:

Time × Frequency × Magnitude

allowing moving or transient emitters to be tracked.

---

### Doppler Processing

Relative motion causes frequency shifts:

Δf = (2v/c)f₀

Doppler processing enables:

* Velocity estimation
* Target discrimination
* Motion tracking

This forms the basis of radar speed measurement and moving-target indication.

---

### Time-Frequency Uncertainty Principle

A fundamental trade-off exists:

* Long observation windows → excellent frequency resolution
* Short observation windows → excellent temporal resolution

No transform can maximize both simultaneously.

This trade-off drives STFT window selection in practical systems.

---

### Adaptive Detection (CFAR)

Real radar systems rarely use fixed thresholds.

Instead they employ adaptive detectors such as:

CFAR (Constant False Alarm Rate)

which estimate local noise conditions and adjust thresholds dynamically.

This significantly improves performance in cluttered environments.

---

### Electronic Warfare Considerations

Simple threshold detectors can be deceived by:

* Strong interferers
* Intentional jamming
* Closely spaced emitters

Real-world systems therefore combine:

* Adaptive thresholding
* Tracking filters
* Temporal consistency analysis
* Multi-frame target association

to distinguish genuine targets from deceptive emissions.

---

# Future Extensions

Natural extensions of this project include:

* Window functions (Hann, Hamming, Blackman)
* STFT and spectrogram generation
* Doppler estimation
* Adaptive CFAR detection
* I/Q complex baseband processing
* Multi-target tracking
* Kalman filtering
* Beamforming and phased-array concepts
* MIMO radar processing
* Electronic warfare and jammer analysis

---

# Educational Objective

The purpose of this project is not merely to apply an FFT.

It is to build intuition for how modern sensing systems transform raw time-domain measurements into actionable information.

The implementation demonstrates how signal generation, noise modeling, spectral analysis, target detection, filtering, and reconstruction fit together into a coherent DSP workflow—the same conceptual foundation that underlies contemporary radar, communications intelligence, and spectrum-monitoring systems.
