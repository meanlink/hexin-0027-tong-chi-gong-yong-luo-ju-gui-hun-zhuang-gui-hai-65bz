"""一维高斯核密度分类。

旧实现用 sklearn 的 GaussianMixture 拟合校准券，EM 会把每个分量的权重学成分量
样本占比。左槽若多录两套重复读数，权重就从 1/2 漂到 3/5，对称中点处的后验被
人为推向券多的一侧（本题场景约 75%）。重复券是重复测量证据，不是齿片归属的
类先验，因此这里改为：

* 每个槽各自用校准券做高斯核密度（KDE），只描述"该槽件读数长什么样"；
* 所有槽使用等先验，券多不提升归属先验；
* 全部槽共用一个由合并样本按 Silverman 法则得到的带宽，保证对对称公称值
  （例如相差 50 μm 的两槽正中读数）给出精确 50/50 的后验。
"""

from hashlib import sha256
import json
import math
from statistics import median

import numpy as np


class CalibrationGap(ValueError):
    """Reference coupon evidence cannot identify the registered pitches."""


def _silverman_bandwidth(values: np.ndarray) -> float:
    """Silverman 经验法则带宽，单位与读数一致（微米）。"""
    std = float(np.std(values, ddof=1)) if values.size > 1 else 0.0
    if std <= 0.0:
        raise CalibrationGap("Reference readings have no spread to fit a density")
    return (4.0 / (3.0 * values.size)) ** 0.2 * std


def fit(slots):
    if any(len(slot["readings"]) < 8 for slot in slots):
        raise CalibrationGap("Each checked-out slot needs eight reference readings")
    centers = [slot["pitch_um"] for slot in slots]
    gap = min(b - a for a, b in zip(centers, centers[1:]))
    if gap < 20:
        raise CalibrationGap("Reference pitches are too close for this measurement protocol")

    pooled = np.asarray(
        [float(value) for slot in slots for value in slot["readings"]], dtype=float,
    )
    bandwidth = _silverman_bandwidth(pooled)

    densities = []
    for slot, center in zip(slots, centers, strict=True):
        readings = np.asarray([float(value) for value in slot["readings"]], dtype=float)
        if np.max(np.abs(readings - center)) > min(35, gap * 0.4):
            raise CalibrationGap("Reference readings drift away from the registry pitch")
        densities.append(readings)

    model = {"bandwidth": bandwidth, "kernels": densities}
    # 保持旧签名：origin/order 仍返回，KDE 下槽序与入参快照一致，order 为恒等排列。
    origin = centers[0]
    order = np.arange(len(slots))
    digest = sha256(json.dumps(slots, sort_keys=True).encode()).hexdigest()
    return model, origin, order, digest, int(pooled.size)


def _log_kernel_density(readings: np.ndarray, bandwidth: float, point: float) -> float:
    # log 域求和，避免不同槽读数数量不同导致的下溢；数量差异只影响归一化常数，
    # 且所有核共用带宽，该常数在后验归一化时抵消。
    squared = -0.5 * ((readings - point) / bandwidth) ** 2
    constants = math.log(1.0 / (readings.size * bandwidth * math.sqrt(2.0 * math.pi)))
    return float(np.logaddexp.reduce(squared) + constants)


def classify(model, origin, order, slots, piece):
    readings = piece["readings"]
    center = median(readings)
    span = max(readings) - min(readings)
    bandwidth = model["bandwidth"]
    # 等先验：log(1/槽数) 对所有槽相同，归一化后抵消，不再随券数变化。
    log_unnorm = np.asarray(
        [_log_kernel_density(kernel, bandwidth, center) for kernel in model["kernels"]],
        dtype=float,
    )
    posteriors = np.exp(log_unnorm - np.logaddexp.reduce(log_unnorm))
    posteriors = posteriors[order]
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
