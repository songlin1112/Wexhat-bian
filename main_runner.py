# -*- coding: utf-8 -*-
import requests
import pandas as pd
import numpy as np
from datetime import datetime

# ==================== 配置区 ====================
# 请把你的 Server酱 SendKey 填在引号里面（例如 "SCT26xxxx..."）
SERVERCHAN_SENDKEY = "SCT452431TcBo6F3YcAmp7S59FCpMEcUJA" 
# =================================================

def fetch_klines(symbol="SOLUSDT", interval="1h", limit=100):
    url = "https://fapi.binance.com/fapi/v1/klines"
    res = requests.get(url, params={"symbol": symbol, "interval": interval, "limit": limit}, timeout=10)
    res.raise_for_status()
    df = pd.DataFrame(res.json(), columns=[
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trades", "taker_buy_base", "taker_buy_quote", "ignore"
    ])
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)
    df["time"] = pd.to_datetime(df["open_time"], unit="ms") + pd.Timedelta(hours=8)
    return df[["time", "open", "high", "low", "close", "volume"]]

def calculate_indicators(df):
    df = df.copy()
    df["EMA20"] = df["close"].ewm(span=20, adjust=False).mean()
    df["EMA50"] = df["close"].ewm(span=50, adjust=False).mean()
    prev_close = df["close"].shift(1)
    tr1 = df["high"] - df["low"]
    tr2 = (df["high"] - prev_close).abs()
    tr3 = (df["low"] - prev_close).abs()
    df["TR"] = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    df["ATR14"] = df["TR"].rolling(window=14).mean()
    delta = df["close"].diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI14"] = 100 - (100 / (1 + rs))
    df["VOL_MA20"] = df["volume"].rolling(window=20).mean()
    df["VOL_RATIO"] = df["volume"] / df["VOL_MA20"]
    return df

def check_4h_trend(df_4h):
    latest = df_4h.iloc[-2]
    if latest["close"] > latest["EMA50"] and latest["EMA20"] > latest["EMA50"]:
        return "BULLISH"
    elif latest["close"] < latest["EMA50"] and latest["EMA20"] < latest["EMA50"]:
        return "BEARISH"
    else:
        return "RANGE"

def evaluate_1h_signals(df_1h, trend):
    if trend == "RANGE":
        return {"valid": False, "reason": "4h震荡市，按纪律不操作"}
    curr = df_1h.iloc[-2]
    prev = df_1h.iloc[-3]
    conditions = []
    
    if (curr["low"] <= curr["EMA20"] <= curr["high"] or curr["low"] <= curr["EMA50"] <= curr["high"]):
        if (trend == "BULLISH" and curr["close"] > curr["open"] and curr["close"] > prev["high"]) or \
           (trend == "BEARISH" and curr["close"] < curr["open"] and curr["close"] < prev["low"]):
            conditions.append("回踩均线反转")
            
    rh = df_1h["high"].iloc[-20:-2].max()
    rl = df_1h["low"].iloc[-20:-2].min()
    if trend == "BULLISH" and curr["low"] <= rh <= curr["high"]:
        conditions.append("突破前高回踩确认")
    elif trend == "BEARISH" and curr["low"] <= rl <= curr["high"]:
        conditions.append("突破前低回踩确认")
        
    if trend == "BULLISH" and prev["RSI14"] < 35 and curr["RSI14"] > prev["RSI14"]:
        conditions.append("RSI超卖拐头")
    elif trend == "BEARISH" and prev["RSI14"] > 65 and curr["RSI14"] < prev["RSI14"]:
        conditions.append("RSI超买拐头")
        
    if curr["VOL_RATIO"] >= 1.5:
        conditions.append(f"放量({curr['VOL_RATIO']:.1f}倍)")

    if len(conditions) >= 2:
        return {
            "valid": True, "trend": trend, "conditions": conditions,
            "entry": curr["close"], "atr": curr["ATR14"], "rh": rh, "rl": rl
        }
    return {"valid": False, "reason": f"条件不足2条(当前满足{len(conditions)}条)"}

def calculate_plan(sig):
    if not sig["valid"]: return sig
    risk_usdt = 0.70
    if sig["trend"] == "BULLISH":
        sl = sig["rl"] - (0.5 * sig["atr"])
        dist = sig["entry"] - sl
        tp1 = sig["entry"] + dist
        tp2 = sig["entry"] + (2 * dist)
        tp3 = sig["entry"] + (3 * dist)
    else:
        sl = sig["rh"] + (0.5 * sig["atr"])
        dist = sl - sig["entry"]
        tp1 = sig["entry"] - dist
        tp2 = sig["entry"] - (2 * dist)
        tp3 = sig["entry"] - (3 * dist)
        
    if dist <= 0.1: dist = 0.5 * sig["atr"]
    qty = risk_usdt / dist
    sig.update({"sl": sl, "dist": dist, "qty": qty, "val": qty * sig["entry"], "tp1": tp1, "tp2": tp2, "tp3": tp3})
    return sig

def send_alert(title, content):
    if SERVERCHAN_SENDKEY.strip() and SERVERCHAN_SENDKEY != "填写你的Server酱Key":
        try:
            requests.post(f"https://sctapi.ftqq.com/{SERVERCHAN_SENDKEY.strip()}.send", data={"title": title, "desp": content}, timeout=5)
        except Exception as e:
            print("推送失败:", e)

def main():
    print(f"--- 巡检开始 [{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ---")
    
    # 🚨【临时测试推送】：每次运行都会强制发一条微信，用来验证微信连通性！
    send_alert("🚨 微信连通性测试", f"云端机器人运行正常！当前测试时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        df_4h = calculate_indicators(fetch_klines("SOLUSDT", "4h", 100))
        df_1h = calculate_indicators(fetch_klines("SOLUSDT", "1h", 100))
    except Exception as e:
        print("获取行情异常:", e)
        return

    trend = check_4h_trend(df_4h)
    signal = evaluate_1h_signals(df_1h, trend)
    if not signal["valid"]:
        print("未达标:", signal["reason"])
        return

    plan = calculate_plan(signal)
    direction = "🟢 做多 (LONG)" if plan["trend"] == "BULLISH" else "🔴 做空 (SHORT)"
    msg = f"""
📌 信号推送 | SOL/USDT | {direction}
--------------------------------------------------
🔹 触发条件: {', '.join(plan['conditions'])}
🔹 进场区间: {plan['entry']:.2f} USDT
🔹 硬止损位: {plan['sl']:.2f} USDT (0.5x ATR 防插针)
🎯 目标位: 1R({plan['tp1']:.2f}) | 2R({plan['tp2']:.2f}) | 3R({plan['tp3']:.2f})
💰 建议名义价值: {plan['val']:.1f}U (7x 杠杆，1R风险=0.7U)
--------------------------------------------------
""".strip()
    print(msg)
    send_alert(f"🚨 SOL交易信号: {plan['trend']}", msg)

if __name__ == "__main__":
    main()
