from hashlib import sha256
import json
from statistics import median

import numpy as np
from sklearn.mixture import GaussianMixture


class CalibrationGap(ValueError):
    """Reference coupon evidence cannot identify the registered pitches."""


def fit(slots):
    if any(len(slot["readings"]) < 8 for slot in slots):
        raise CalibrationGap("Each checked-out slot needs eight reference readings")
    centers = [slot["pitch_um"] for slot in slots]
    gap = min(b - a for a, b in zip(centers, centers[1:]))
    if gap < 20:
        raise CalibrationGap("Reference pitches are too close for this measurement protocol")
    origin = centers[0]
    # Standardize by 100 micrometres to keep fitted covariances well scaled.
    records = [(value - origin) / 100 for slot in slots for value in slot["readings"]]
    initial_means = np.asarray([(value - origin) / 100 for value in centers]).reshape(-1, 1)
    model = GaussianMixture(
        n_components=len(slots), means_init=initial_means,
        weights_init=np.full(len(slots), 1 / len(slots)),
        precisions_init=np.full((len(slots), 1, 1), 100.0),
        reg_covar=0.0001, max_iter=200, random_state=27,
    ).fit(np.asarray(records).reshape(-1, 1))
    order = np.argsort(model.means_.ravel())
    fitted_centers = model.means_.ravel()[order] * 100 + origin
    if not model.converged_ or np.max(np.abs(fitted_centers - centers)) > min(35, gap * 0.4):
        raise CalibrationGap("Fitted components do not anchor to the registry pitches")
    digest = sha256(json.dumps(slots, sort_keys=True).encode()).hexdigest()
    return model, origin, order, digest, len(records)


def classify(model, origin, order, slots, piece):
    readings = piece["readings"]
    center = median(readings)
    span = max(readings) - min(readings)
    posteriors = model.predict_proba([[(center - origin) / 100]])[0][order]
    best = int(np.argmax(posteriors))
    slot = slots[best]
    reasons = []
    if posteriors[best] < 0.90:
        reasons.append("posterior_overlap")
    if abs(center - slot["pitch_um"]) > 20:
        reasons.append("off_nominal_pitch")
    if span > 30:
        reasons.append("inconsistent_repeats")
    if piece["intake_stamp"] != slot["engraved_stamp"]:
        reasons.append("stamp_missing_or_disagrees")
    likelihoods = [
        (candidate["slot_code"], round(float(probability), 6))
        for candidate, probability in zip(slots, posteriors, strict=True)
    ]
    return center, span, slot["slot_code"], likelihoods[best][1], reasons, likelihoods
