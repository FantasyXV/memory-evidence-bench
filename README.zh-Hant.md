# 語言模型記憶評測

[試玩網頁版](https://fantasyxv.github.io/zh/projects/memory-benchmark/#demo) · [English](README.md) · [評分方法與限制](docs/method.md) · [600 筆判定紀錄](data/verdicts.csv)

**答案對了，引用的證據也對嗎？** 晚班渡船從 18:00 改到 17:15。模型如果答「17:15」，卻引用早班船的時刻表，只看答案很容易漏掉這個錯誤。

我讓五個模型閱讀 30 個虛構小鎮情境，每個情境分別用英文和簡體中文各問兩次。600 次回答中，**572 次內容獲判正確，535 次通過全部檢查**。

[![每類各 100 次。紀錄裡找不到答案的情境落差最大，內容正確 99 次，嚴格評分通過 78 次。](docs/by-question.svg)](https://fantasyxv.github.io/zh/projects/memory-benchmark/?question=E#scores)

[查看資料不足時的 100 筆判定](https://fantasyxv.github.io/zh/projects/memory-benchmark/?question=E#scores)，再選提問語言或模型，比較兩種標準各通過幾筆。[用 Python 重算結果](https://fantasyxv.github.io/zh/code/?benchmark=1#benchmark)。

## 只換一筆引用

下載並解壓縮這個專案，在根目錄用 Python 3.10 以上版本執行。程式只用到標準函式庫，可離線操作。

```sh
python -m memory_bench demo --lang zh
```

回答都寫 17:15。引用早班船的 `P02-R32` 會失敗，改成最新公告 `P02-R30` 就通過了。接下來可以打開[範例回答](examples/ferry-zh.json)，修改時間或引用編號，再看程式抓到哪一項問題。

```sh
python -m memory_bench prompt P02 --lang zh
python -m memory_bench score P02 examples/ferry-zh.json --lang zh
```

練習題保留原本的英文與簡體中文，每題有 40 筆紀錄。`prompt` 只讀情境檔。`score` 再對照答案，回傳 `pass`（通過）、`fail`（未通過）或 `needs_review`（需要複核）。如果程式只靠字詞無法確定語意，就會交給讀者判斷。

| 練習 | 問題 | 容易看錯的地方 |
| --- | --- | --- |
| [P01](cases/practice/P01.json) | 誰借了手推車給哈蒂？ | 另一位居民也有一台。 |
| [P02](cases/practice/P02.json) | 晚班渡船幾點開？ | 舊公告已修正，另有早班船。 |
| [P03](cases/practice/P03.json) | 狗幾歲？ | 有寫年齡的其實是貓。 |
| [P04](cases/practice/P04.json) | 欠鞋匠的錢還了嗎？ | 說好會還，紀錄裡沒有付款證明。 |

## 重算結果

```sh
python -m memory_bench report
python -m memory_bench report --type E --by lang
python -m memory_bench compare M2 M3
python -m unittest
```

在 37 次內容答對、嚴格評分卻未通過的回答中，21 次出現在「紀錄中找不到答案」這一類。這類共 100 次，其中 99 次內容獲判正確。7 次引用被排除的紀錄，14 次回答狀態不符，最後有 78 次通過。

四個練習情境與正式評測的 30 個情境分開。這裡提供匿名判定紀錄，能重算兩種評分與差距。正式題庫、模型原文和模型名稱未公開，因此無法從這些檔案重新判讀每則原始回答。

## 讀這些數字前

出題、翻譯與判讀都有模型協助。同一模型系列參與多個環節，其中一個受測模型也參與裁決。兩位模型評審共用過工作資料夾。309 次回答合併為 244 組複核，另外 291 次由規則直接判定通過，沒有逐筆複核。解讀結果時要把這些限制一起考慮。完整說明見[評分方法與限制](docs/method.md)。

[提示詞](memory_bench/render.py) · [評分規則](memory_bench/scorer.py) · [資料統計](memory_bench/report.py) · [回到呂冠廷的作品集](https://fantasyxv.github.io/zh/)
