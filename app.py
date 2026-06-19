"""
Exposes a single POST endpoint /api/process that runs the full DSP
pipeline (dsp_core.run_pipeline) and returns every stage as JSON for
the frontend to plot.

"""

from flask import Flask, request, jsonify, send_from_directory
import numpy as np
import io
import csv

from dsp_core import run_pipeline

app = Flask(__name__, static_folder="static")

MAX_SAMPLES = 20000  # guardrail: don't let a huge upload freeze the FFT


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/api/process", methods=["POST"])
def process():
    """
    Expects JSON body:
    {
        "frequencies": [50, 120, 300],
        "amplitudes":  [1.0, 0.6, 0.8],
        "duration": 1.0,
        "sample_rate": 2000,
        "noise_std": 0.8,
        "filter_mode": "both" | "threshold" | "bandpass",
        "bandwidth_hz": 5.0,
        "threshold_ratio": 0.15,
        "custom_signal_csv": "0.1,0.2,-0.3,..."   (optional, overrides synthesis)
    }
    """
    data = request.get_json(force=True)

    try:
        frequencies = data.get("frequencies", [50, 120, 300])
        amplitudes = data.get("amplitudes", [1.0, 0.6, 0.8])
        duration = float(data.get("duration", 1.0))
        sample_rate = float(data.get("sample_rate", 2000))
        noise_std = float(data.get("noise_std", 0.5))
        filter_mode = data.get("filter_mode", "both")
        bandwidth_hz = float(data.get("bandwidth_hz", 5.0))
        threshold_ratio = float(data.get("threshold_ratio", 0.15))
        custom_csv = data.get("custom_signal_csv")

        custom_signal = None
        if custom_csv:
            custom_signal = parse_custom_signal(custom_csv)
            if len(custom_signal) > MAX_SAMPLES:
                return jsonify({"error": f"Custom signal too long "
                                          f"(max {MAX_SAMPLES} samples)"}), 400
            if len(custom_signal) < 8:
                return jsonify({"error": "Custom signal needs at least 8 samples"}), 400

        if sample_rate <= 0:
            return jsonify({"error": "sample_rate must be positive"}), 400
        if custom_signal is None and len(frequencies) > 0:
            if sample_rate <= 2 * max(frequencies):
                return jsonify({
                    "error": f"sample_rate ({sample_rate} Hz) must exceed twice the "
                              f"highest signal frequency ({max(frequencies)} Hz) to "
                              f"avoid aliasing (Nyquist-Shannon theorem)."
                }), 400

        result = run_pipeline(
            frequencies=frequencies,
            amplitudes=amplitudes,
            duration=duration,
            sample_rate=sample_rate,
            noise_std=noise_std,
            filter_mode=filter_mode,
            bandwidth_hz=bandwidth_hz,
            threshold_ratio=threshold_ratio,
            custom_signal=custom_signal,
        )
        return jsonify(result)

    except (ValueError, TypeError) as e:
        return jsonify({"error": f"Invalid input: {e}"}), 400


def parse_custom_signal(csv_text):
    """
    Parse a pasted/uploaded CSV string of numbers into a float array.
    Accepts either comma-separated or newline-separated values, and
    tolerates a header row of non-numeric text by skipping bad tokens.
    """
    reader = csv.reader(io.StringIO(csv_text))
    values = []
    for row in reader:
        for token in row:
            token = token.strip()
            if not token:
                continue
            try:
                values.append(float(token))
            except ValueError:
                continue  # skip header text / non-numeric junk
    return np.array(values, dtype=float)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
