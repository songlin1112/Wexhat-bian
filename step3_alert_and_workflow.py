# -*- coding: utf-8 -*-
import os
import pandas as pd
from datetime import datetime

JOURNAL_FILE = "交易日志.md"

def check_risk_meltdown(consecutive_losses: int, daily_loss_r: float) -> bool:
    if consecutive_losses >= 2:
        print("【熔断触发】已连续亏损 2 笔，自动暂停 12 小时！")
        return False
    if daily_loss_r >= 3.0:
        print("【熔断触发】今日累计亏损已达 3R，今日收工！")
        return False
    return True

def format_alert_message(trade: dict) -> str:
    symbol = "SOL/USDT"
    direction = "🟢 做多 (LONG)" if trade["trend"] == "BULLISH" else "🔴 做空 (SHORT)"
    msg = f"""
📌 信号推送 | {symbol} | {direction} | 1h主结构触发
--------------------------------------------------
🔹 触发条件: {', '.join(trade['conditions'])}
🔹 进场区间: {trade['entry_price']:.2f} USDT
🔹 硬止损位: {trade['stop_loss']:.2f} USDT (防插针 0.5x ATR)
🎯 目标位: 1R({trade['tp1']:.2f}) | 2R({trade['tp2']:.2f}) | 3R({trade['tp3']:.2f})
💰 建议仓位: 保证金下单 ~0.3-0.5U (名义价值: {trade['position_value_usdt']:.1f}U, 杠杆: {trade['leverage']}x)
⚡ 信号强度: A 级 (双条件共振 + 顺 4h 趋势)
💡 简评: 均线回踩受阻释放动能，盈亏比超 2.5:1
--------------------------------------------------
"""
    return msg.strip()
