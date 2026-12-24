# MSX2版 ファイナルファンタジー 戦闘OSDオーバーレイ（`ff1_overlay`）

openMSX 上で動作している MSX2版『ファイナルファンタジー』（FF1）の戦闘画面に、味方 4 人・敵最大 9 体のリアルタイム戦闘ステータスを OSD（On-Screen Display）で重ねて表示する Tcl スクリプトです。

- **動作環境**：openMSX（最新版を推奨。執筆時点の最新版：21.0）
- **スクリプト置き場**：[`for_openMSX/scripts/`](https://github.com/uniskie/MSX_GAME_TOOL/tree/main/FF1SaveEditor/for_openMSX/scripts/)
- **関連ツール（GitHub Pages）**：[MSX2版 FF1 セーブデータエディタ（FF1SaveEditor）](https://uniskie.github.io/MSX_GAME_TOOL/FF1SaveEditor/)
- **関連ツールリポジトリ**：[`FF1SaveEditor/`](https://github.com/uniskie/MSX_GAME_TOOL/tree/main/FF1SaveEditor/)

## ファイル構成

[for_openMSX/scripts/](./for_openMSX/scripts/) 内の以下の 2 ファイルを使用します。

| ファイル名                    | 役割                                                                        |
| :---------------------------- | :-------------------------------------------------------------------------- |
| `_ff1_battle_overlay.tcl`     | MSX2版 FF1 戦闘 OSD オーバーレイ本体                                        |
| `lazy_ff1_battle_overlay.tcl` | openMSX 起動時に `ff1_overlay` コマンドをオンデマンド読込登録するスクリプト |

## 主な機能・表示内容

- **戦闘状態の自動検出**：戦闘中のみ自動でオーバーレイを表示し、戦闘終了後は 15 フレームの猶予後に OSD を破棄してチラつきを防ぎます。
- **味方ステータス表示（4 人分）**：画面右側のステータスウィンドウに合わせて配置され、以下をリアルタイムに表示します。
  - スロット番号・ジョブ名（戦士〜黒魔導士の全 12 ジョブ）・レベル
  - 現在 HP / 最大 HP（残量割合で色分け：50%以上=緑 / 50%未満=黄 / 25%未満=赤 / 0=灰）
  - 攻撃力・防御力
  - 命中率（ヒット回数）・回避率
  - 魔法防御・状態異常
- **敵ステータス表示（最大 9 体分）**：各敵キャラクターの表示座標に追従して頭上に枠を表示します（未出現・無効スロットおよび死亡済みの敵は非表示。画面上端からはみ出る場合は敵の上部へ重ねて配置）。
  - 現在 HP / 最大 HP（残量割合で色分け）
  - 攻撃力・防御力
  - 命中率・回避率
  - 魔法防御・状態異常
- **状態異常の表記**：`OK`（正常）、`死`（死亡）、`石`（石化）、`毒`（毒）、`暗`（暗闇）、`痺`（麻痺）、`眠`（睡眠）、`沈`（沈黙）、`混`（混乱）
- **差分更新**：値や座標が変化した項目のみ OSD を再描画し、負荷を抑えています。

## インストール方法（openMSX への配置）

### 1. openMSX のユーザースクリプトフォルダを確認する

openMSX を起動し、**`F10`** キー（macOS などで別割り当ての場合はコンソールを開く操作）でコンソールを開き、以下を実行して配置先を確認します。

```tcl
puts [file join $::env(OPENMSX_USER_DATA) scripts]
```

代表的なパスは以下のとおりです。

- **Windows**：`%USERPROFILE%\Documents\openMSX\share\scripts\`
- **macOS / Linux**：`~/.openMSX/share/scripts/`

※ `scripts` フォルダや後述の `skins` フォルダが存在しない場合は新規作成してください。

### 2. スクリプトと日本語フォントを配置する

スクリプト 2 ファイルを `scripts/` フォルダへコピーします。また、ジョブ名・項目名・状態異常に日本語を表示するため、日本語対応 TTF フォント（既定設定では `BIZUDGothic-Regular.ttf`）を `skins/` フォルダへ配置することを推奨します。

```text
<OPENMSX_USER_DATA>/
├── scripts/
│   ├── _ff1_battle_overlay.tcl
│   └── lazy_ff1_battle_overlay.tcl
└── skins/
    └── BIZUDGothic-Regular.ttf   （日本語フォント・推奨）
```

> **lazy 登録について**  
> openMSX は起動時に `scripts/` フォルダ内の先頭が `_` 以外の `.tcl` ファイルを自動読み込みします。`lazy_ff1_battle_overlay.tcl` を配置しておくと、`ff1_overlay` コマンドが自動で登録され、初回実行時に `_ff1_battle_overlay.tcl` が読み込まれます。  
> すでに独自の遅延登録ファイル（`lazy_add_private.tcl` 等）を使っている場合は、`lazy_ff1_battle_overlay.tcl` を置かずに既存ファイルへ以下の 1 行を追記しても構いません。
>
> ```tcl
> register_lazy "_ff1_battle_overlay.tcl" {ff1_overlay}
> ```

> **フォントが見つからない場合**  
> 指定したフォントファイルが存在しない場合は openMSX 標準フォントへ自動でフォールバックします（ただし日本語文字は正しく表示されません）。別の日本語フォントを使う場合は、`_ff1_battle_overlay.tcl` 内の `font_path` を変更してください。

### 3. openMSX を再起動する（または手動読み込み）

ファイル配置後に openMSX を再起動すると、`ff1_overlay` コマンドが利用可能になります。  
再起動せずにその場で読み込みたい場合は、openMSX コンソールで以下を実行します。

```tcl
source [file join $::env(OPENMSX_USER_DATA) scripts _ff1_battle_overlay.tcl]
```

## openMSX での操作方法

本スクリプトは読み込み時点の初期状態が **ON** になっています。

- **`lazy_ff1_battle_overlay.tcl` による遅延読み込みを使う場合**：openMSX 起動直後は本体がまだ読み込まれていないため、最初にコンソールからコマンド（例：`ff1_overlay on`）を実行したタイミングで本体が読み込まれて動作を開始します。
- **手動 `source` で直接読み込んだ場合**：読み込んだ時点で即座に ON になっています（一時的に無効化したい場合は `ff1_overlay off` を実行してください）。

1. openMSX で MSX2版『ファイナルファンタジー』を起動します。
2. **`F10`** キーで openMSX コンソールを開き、コマンドを実行します（初回起動時または `off` からの再有効化時）。

```tcl
ff1_overlay on
```

### コマンド一覧

openMSX コンソールでは Tab キーによるサブコマンド補完（`ff1_overlay <Tab>`、`ff1_overlay help <Tab>`）および `help ff1_overlay` に対応しています。

| コマンド                    | 説明                                                                                        |
| :-------------------------- | :------------------------------------------------------------------------------------------ |
| `ff1_overlay on`            | オーバーレイ表示を ON にする                                                                |
| `ff1_overlay off`           | オーバーレイ表示を OFF にし、表示中の OSD を破棄する                                        |
| `ff1_overlay toggle`        | オーバーレイの ON / OFF を切り替える                                                        |
| `ff1_overlay status`        | オーバーレイの ON/OFF、戦闘検出状態、OSD 表示状態、フォントの有無を表示する                 |
| `ff1_overlay help [subcmd]` | 全体または指定サブコマンド（`on` / `off` / `toggle` / `status` / `help`）のヘルプを表示する |

※ 引数なしで `ff1_overlay` を実行した場合は全体ヘルプが表示されます。

### スクリプト編集後の再読み込み（リロード）

フォント設定やオフセット値を書き換えたあと、openMSX を再起動せずに反映するにはコンソールで以下を実行します。既存の監視ループと OSD は自動で破棄されてから再起動されます。

```tcl
source [file join $::env(OPENMSX_USER_DATA) scripts _ff1_battle_overlay.tcl]
```

## カスタマイズ

`_ff1_battle_overlay.tcl` 冒頭の変数を書き換えることで、フォントや敵枠の表示位置を微調整できます。

| 変数名           | 既定値                                             | 用途                              |
| :--------------- | :------------------------------------------------- | :-------------------------------- |
| `font_path`      | `$OPENMSX_USER_DATA/skins/BIZUDGothic-Regular.ttf` | OSD に使用する TTF フォントのパス |
| `font_size`      | `5`                                                | OSD テキストの文字サイズ          |
| `enemy_offset_x` | `-18`                                              | 敵ステータス枠の X 方向オフセット |
| `enemy_offset_y` | `-22`                                              | 敵ステータス枠の Y 方向オフセット |

## 参照している主な RAM アドレス（MSX2版 FF1）

本スクリプトはメモリを**読み取るのみ**で、ゲーム側の RAM を書き換えることはありません。

| アドレス                        | 内容                                                                                      |
| :------------------------------ | :---------------------------------------------------------------------------------------- |
| `0x8000`–`0x8003`              | 戦闘モジュール常駐判定（`ED 73 C2 80`）                                                   |
| `0x3400 + i * 72`（`i = 0..3`） | 味方戦闘データ（ジョブ、状態異常、HP/最大HP、攻撃、命中、防御、回避、魔防、Lv、ヒット数） |
| `0xBC66 + i`（`i = 0..8`）      | 敵スロットのモンスター ID（`0xFF` または `> 127` は未出現・無効）                         |
| `0x3520 + i * 30`（`i = 0..8`） | 敵戦闘データ（HP/最大HP、回避、防御、命中、攻撃、魔防、状態異常）                         |
| `0xBC87 + i * 2`（`i = 0..8`）  | 敵キャラクターの表示座標（X, Y）                                                          |

## トラブルシューティング

- **戦闘に入っても表示されない**：`ff1_overlay status` を実行し、`Overlay : ON` および `Battle  : Active` になっているか確認してください。
- **日本語が文字化け・空白になる**：`ff1_overlay status` の `Font` 欄を確認し、`MISSING -> default font` と表示されている場合は、`<OPENMSX_USER_DATA>/skins/` に日本語対応 TTF フォントを配置して `font_path` とファイル名が一致しているか確認してください。
