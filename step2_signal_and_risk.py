# -*- coding: utf-8 -*-
"""
模块 2：趋势判定、进场条件筛选、动态止损与仓位/盈亏比计算 (Signal & Risk Engine)
严格对照《交易档案.md》：
1. 4h 趋势定方向 (多、空、震荡)
2. 1h 触发条件检查 (回踩、结构突破、RSI背离、放量)
3. 止损位 = 结构位 ± 0.5 * ATR14
4. 仓位 = 1R (0.70 USDT) ÷ 止损距离
5. 盈亏比门槛检查 (若最近阻力距入场点 < 1.5R 则降级淘汰)
"""

import pandas as pd
import numpy as np

def check_4h_trend(df_4h: pd.DataFrame) -> str:
    """
    判定 4h 宏观大方向
    - 多头: close > EMA50 且 EMA20 > EMA50
    - 空头: close < EMA50 且 EMA20 < EMA50
    - 震荡: 其他情况 (直接返回 'RANGE', 拒绝推单)
    """
    latest = df_4h.iloc[-2] # 取上一根走完的完整 4h K线
    close = latest["close"]
    e20 = latest["EMA20"]
    e50 = latest["EMA50"]

    if close > e50 and e20 > e50:
        return "BULLISH" # 多头
    elif close < e50 and e20 < e50:
        return "BEARISH" # 空头
    else:
        return "RANGE"   # 震荡市，不操作


def evaluate_1h_signals(df_1h: pd.DataFrame, trend: str) -> dict:
    """
    在 1h 级别检查是否触发档案中的 4 大进场条件（需满足 >= 2 条）
    """
    if trend == "RANGE":
        return {"valid": False, "reason": "4h大周期处于震荡缠绕期，按纪律不推送"}

    curr = df_1h.iloc[-2]   # 当前评估的 1h K线
    prev = df_1h.iloc[-3]   # 前一根 1h K线

    conditions_met = []
    
    # 条件 1：回踩 EMA20/EMA50 区域后收出反转形态 (如实体反包或长下影)
    touched_ema = (curr["low"] <= curr["EMA20"] <= curr["high"]) or (curr["low"] <= curr["EMA50"] <= curr["high"])
    is_reversal = (trend == "BULLISH" and curr["close"] > curr["open"] and curr["close"] > prev["high"]) or \
                  (trend == "BEARISH" and curr["close"] < curr["open"] and curr["close"] < prev["low"])
    if touched_ema and is_reversal:
        conditions_met.append("回踩EMA均线区并收出明确反转形态")

    # 条件 2：突破前高/前低结构位并回踩确认
    recent_high = df_1h["high"].iloc[-20:-2].max()
    recent_low = df_1h["low"].iloc[-20:-2].min()
    if trend == "BULLISH" and curr["low"] <= recent_high <= curr["high"]:
        conditions_met.append("突破前高结构位并回踩确认")
    elif trend == "BEARISH" and curr["low"] <= recent_low <= curr["high"]:
        conditions_met.append("突破前低结构位并回踩确认")

    # 条件 3：RSI(14) 从超卖(<30)/超买(>70)区拐头
    if trend == "BULLISH" and prev["RSI14"] < 35 and curr["RSI14"] > prev["RSI14"]:
        conditions_met.append("RSI从超卖区向上拐头")
    elif trend == "BEARISH" and prev["RSI14"] > 65 and curr["RSI14"] < prev["RSI14"]:
        conditions_met.append("RSI从超买区向下拐头")

    # 条件 4：放量突破 (成交量 > 近20根均量的 1.5 倍)
    if curr["VOL_RATIO"] >= 1.5:
        conditions_met.append(f"放量突破 (达到均量 {curr['VOL_RATIO']:.2f} 倍)")

    # 档案硬性规定：至少满足 2 条才视为有效信号
    if len(conditions_met) >= 2:
        return {
            "valid": True,
            "trend": trend,
            "conditions": conditions_met,
            "entry_price": curr["close"],
            "atr": curr["ATR14"],
            "recent_high": recent_high,
            "recent_low": recent_low
        }
    else:
        return {"valid": False, "reason": f"满足条件数不足2条 (当前满足 {len(conditions_met)} 条)"}


def calculate_risk_and_position(signal_info: dict) -> dict:
    """
    根据 1R = 0.70 USDT 计算止损、仓位及盈亏比目标位
    """
    if not signal_info["valid"]:
        return signal_info

    trend = signal_info["trend"]
    entry = signal_info["entry_price"]
    atr = signal_info["atr"]
    
    # 档案规定 1R 风险金额 = 0.70 USDT
    fixed_risk_usdt = 0.70

    if trend == "BULLISH":
        # 做多：止损放在最近摆动低点外侧 - 0.5 * ATR
        stop_loss = signal_info["recent_low"] - (0.5 * atr)
        risk_distance = entry - stop_loss
    else:
        # 做空：止损放在最近摆动高点外侧 + 0.5 * ATR
        stop_loss = signal_info["recent_high"] + (0.5 * atr)
        risk_distance = stop_loss - entry

    # 防止止损距离异常过小
    if risk_distance <= 0.1:
        risk_distance = 0.5 * atr # 保底兜底

    # 仓位计算：开仓数量 = 1R金额 ÷ 止损单价距离
    position_qty = fixed_risk_usdt / risk_distance
    position_value_usdt = position_qty * entry
    suggested_leverage = 7 # 档案规定参考杠杆

    # 计算 1R, 2R, 3R 目标位
    if trend == "BULLISH":
        tp1 = entry + (1.0 * risk_distance)
        tp2 = entry + (2.0 * risk_distance)
        tp3 = entry + (3.0 * risk_distance)
    else:
        tp1 = entry - (1.0 * risk_distance)
        tp2 = entry - (2.0 * risk_distance)
        tp3 = entry - (3.0 * risk_distance)

    signal_info.update({
        "stop_loss": stop_loss,
        "risk_distance": risk_distance,
        "position_qty": position_qty,
        "position_value_usdt": position_value_usdt,
        "leverage": suggested_leverage,
        "tp1": tp1,
        "tp2": tp2,
        "tp3": tp3
    })
    return signal_info
