# 港美股量化選股器（GitHub 全自動版）

每個交易日由 GitHub Actions 自動更新數據並發布網頁，不需要開電腦，也不依賴任何 AI 對話。

- 網址：https://alvinccngan.github.io/hk-us-screener/
- 排程：香港時間 週二至週六 06:30（`.github/workflows/daily.yml`），也可在 Actions 頁面手動執行
- 數據源：Yahoo Finance（yfinance）；股票池見 `universe.json`（港股約425（恒指、恒生科指全部成分股＋恒生綜指市值>150億港元）+ 美股約282（道指、標普500、納指100、費半成分股中市值>400億美元））
- 品質檢查不合格時不發布，網頁保留上一次成功的版本

與 Futu 版（Claude 排程，另有網址）的數據源不同，分數與名單會有小幅差異。僅作篩選工具，非買賣建議。
