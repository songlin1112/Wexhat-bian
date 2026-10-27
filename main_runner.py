# -*- coding: utf-8 -*-
import requests
from datetime import datetime
from step1_data_and_indicators import fetch_klines, calculate_indicators
from step2_signal_and_risk import check_4h_trend, evaluate_1h_signals, calculate_risk_and_position
from step3_alert_and_workflow import check_risk_meltdown, format_alert_message

# 在这里填入你的微信 Server酱 SendKey (留空则只在云端日志打印)
SERVERCHAN_SENDKEY = "SCT452431TcBo6F3YcAmp7S59FCpMEcUJA" 

def send_mobile_alert(title: str, content: str):
    if SERVERCHAN_SENDKEY:
        try:
            url = f"https://sctapi.ftqq.com/{SERVERCHAN_SENDKEY.strip()}.send"
            requests.post(url, data={"title": title, "desp": content}, timeout=5)
        except Exception as e:
            print("推送异常:", e)

def main():
    print(f"--- 巡检开始 [{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] ---")
    if not check_risk_meltdown(consecutive_losses=0, daily_loss_r=0.0):
        return
    try:
        df_4h = calculate_indicators(fetch_klines("SOLUSDT", "4h", 100))
        df_1h = calculate_indicators(fetch_klines("SOLUSDT", "1h", 100))
    except Exception as e:
        print("获取行情失败:", e)
        return

    trend = check_4h_trend(df_4h)
    signal = evaluate_1h_signals(df_1h, trend)
    if not signal["valid"]:
        print("当前未达标:", signal['reason'])
        return

    trade_plan = calculate_risk_and_position(signal)
    alert_text = format_alert_message(trade_plan)
    print(alert_text)
    
    send_mobile_alert(
        title=f"🚨 发现 SOL 交易信号！({trade_plan['trend']})",
        content=alert_text
    )

if __name__ == "__main__":
    main()

