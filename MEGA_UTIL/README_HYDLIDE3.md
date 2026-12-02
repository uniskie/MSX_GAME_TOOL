# ハイドライド3 MSX1版/MSX2版 用ツール

- ディスクイメージ：[MEGA-UTL.dsk](MEGA-UTL.dsk)
- [Files](https://github.com/uniskie/MSX_GAME_TOOL/tree/main/MEGA_UTIL/FILES/)
- [SourceFiles](https://github.com/uniskie/MSX_GAME_TOOL/tree/main/MEGA_UTIL/SRC/)

## ブラウザ・openMSX 用ツール

実機向けディスクツール（`HYDLIDE3.BAS` / `HYD3CHAR.BAS`）とは別に、PC のブラウザや openMSX 上で利用できるキャラクターデータ編集ツールを用意しています。

- **PACセーブデータエディタ（ブラウザ単体で動作）**
  - [MSX1/2版 ハイドライド3 PACセーブデータエディタ](https://uniskie.github.io/MSX_GAME_TOOL/MEGA_UTIL/html/hydlide3_pac_editor.html)（[source code](https://github.com/uniskie/MSX_GAME_TOOL/tree/main/MEGA_UTIL/html/hydlide3_pac_editor.html) / [説明書](ReadMe_hydlide3_pac_editor.md)）
  - FMPAC / PAC バックアップファイル（8,206バイト）に加えて、`HYDLIDE3.BAS` で保存したキャラクターセーブデータ `.HD3`（1,024バイト）もブラウザ上で読み込み、4人分のステータス・装備・所持品・進行フラグ・配置アイテム等を編集し、チェックサムを自動再計算して保存できます。
- **ライブエディタ（リアルタイム編集モニタ）（openMSX + ブラウザで動作）**
  - [MSX1/2版 ハイドライド3 ライブエディタ（for_openMSX/scripts）](https://github.com/uniskie/MSX_GAME_TOOL/tree/main/MEGA_UTIL/for_openMSX/scripts/)（[説明書](ReadMe_hydlide3_live_editor.md)）
  - openMSX の Tcl スクリプトでローカル HTTP サーバを起動し、動作中のハイドライド3（MSX1/MSX2版）の RAM（プレイ中キャラクタ領域・基本設定・共通一時ワーク）をブラウザからリアルタイムに閲覧・編集できます。

## HYDLIDE3.BAS : 中断・再開＆セーブ支援ユーティリティ

処理乗っ取り系のツールなので、  
ROMカートリッジを挿さずに電源にBASICを起動し、  
BASICプログラムを実行後、  
該当ROMカートリッジを《後挿し》して使用します。  

（スロットは1か2で、拡張スロットも対応しています。）  

``` basic
RUN "HYDLIDE3.BAS"⏎
```

で実行。

### ファイル構成

- [`HYDLIDE3.BAS`](FILES/HYDLIDE3.BAS)   ...本ツール
- [`HYDLIDE3.BIN`](FILES/HYDLIDE3.BIN)   ...マシン語ファイル `0xA000` にロードされる
- [`HYD3-EXP.BIN`](FILES/HYD3-EXP.BIN)   ...マシン語ファイル `0xF975` にロードされる
- [`HYD3CHAR.BAS`](FILES/HYD3CHAR.BAS)   ...キャラクターデータ改造ツール

- `*.HD3`          ...キャラクターセーブデータファイル（4人分）
- `*.H3B`          ...MSX1版状態セーブファイル（RAM+VRAM）
- `*.H3M`          ...MSX2版状態セーブファイル（RAM）
- `*.H3V`          ...MSX2版状態セーブファイル（VRAM）

※ H3Vは128KB以上あるので、2DDフロッピーをかなり圧迫する。

### 対応機種

- MSX/MSX2/MSX2+/MSXturboR
- MSX-DOS/MSX-DOS2対応
- 要:RAM64KB以上（メモリマッパ不要）
- ※MSX2版の場合はMSX2以上 VRAM128KB以上

### 機能(メニュー)

※ ターボR/DOS2対応。  
※ ターボRの場合、ツール処理はR800、ゲーム中はZ80で動作。

- **[G] PLAY GAME**

  新規ゲームを実行する。  
  セーブデータの領域を使う。

  > **HYD3CHAR.BAS** でデータを編集した後は CONTINUE を避け、  
  > **[G]** で**新規ゲーム開始**を。

- **[C] CONTINUE GAME**  
  ※ 諸注意アリ

  中断データがあれば、中断したところから再開する。

  - **※【注意】** → **場面によっては安定しない**可能性がある。
  - **※【注意】** → MSX1と2、異なる**機種をまたぐことはできない。**
  - ※ **MSX2版**はカラーパレットやVDPの状態を復元するために  
    一度Bボタン（RETURNキー）で**メニューを開くと良い。**
  - ※ **再開**の場合、**表RAM** `0C000H` のセーブデータは**破棄**され、  
    **裏RAM**に保存された**中断データエリアのセーブデータが使用される。**
  - ※ 中断データの存在チェックは甘いので、  
    再起動や他のプログラムで部分的に破壊されていても、  
    メモリ内にヘッダが存在すると**誤判定**される事がある。

- **[M] FORCE CAMP NOW**

  プレイ中断中の状態を**強制的にセーブデータ領域に書き込む。**  
  現在位置でキャンプしたのと同じ扱いになる。  
  （※ 回復はしない）

  **実質的に一番安全な状態セーブ**として使用できる。

  （MSX1版の状態をMSX2版で再開できる。その逆も可能。）

- **[L] LOAD CHARACTERS**

  セーブデータ（`*.HD3`、4人分）をディスクから読み込む。  
  そのあと、ゲームを新規実行する。  
  ※ブラウザ版の[PACセーブデータエディタ](ReadMe_hydlide3_pac_editor.md)で編集した `*.HD3` もそのまま読み込めます。

- **[S] SAVE CHARACTERS**

  セーブデータ（`*.HD3`、4人分）をディスクに保存する。  
  ※保存した `*.HD3` はブラウザ版の[PACセーブデータエディタ](ReadMe_hydlide3_pac_editor.md)で直接編集できます。

- **[R] STATE LOAD**  
  **※【非推奨】→ 安定しない**ケースがある。

  中断データをディスクから読み込み、  
  ゲームを中断箇所から再開する。

- **[W] STATE SAVE**  
  **※【非推奨】→ 安定しない**ケースがある。

  中断データをディスクに保存する。

- **[P] COLOR:MSX2/MSX1**

  （MSX1版の場合）MSX1風パレットに切り替える。

- **[E] CHARA DATA EDIT**

  キャラクターデータ改造ツール（`HYD3CHAR.BAS`）を起動する。


### [STOP]キーで拡張ポーズ（ゲーム中）

エミュレータの[STOP]キー割り当て

- BlueMSX : **[PageUp]**
- openMSX : **[F8]**
- 1chipMSX : **[End]**

### 拡張ポーズ中（capsランプ点滅）

- **[STOP]**       ...ゲームに戻る。
- **[CTRL+@]**     ...ゲームを中断してBASICに戻る（**状態は保存される**）
- **[CTRL+HOME]**  ...ゲームをソフトリセットする。
- **[CTRL+F5]**    ...エンディングを強制実行する。（**タイトルデモ中は危険**）  
  （※ サウンドテストにエンディングが含まれない為、追加）

### CTRL+@でBASICに戻った後

- BASICに戻った後 **[C] CONTINUE** で中断した状態から再開できる。
- BASICに戻って **[M]** を押して強制セーブした場合は、  
  **[G] PLAY GAME** で開始して、セーブデータをロード開始する事。
- **[W]** で中断状態をファイルへ保存。  
  **[R]** でファイルに保存した中断データから再開。
- **[S]** でセーブデータをファイルへ保存。（FMPAC/PACやテープの代わり）  
  **[L]** でセーブデータをファイルから読み込む。

### 状態セーブロード機能について

- ゲームを中断してBASICへ戻り、再開する機能

- ディスクへの状態丸ごとセーブロード  
  ※注）SCREEN0以外に切り替えるとVRAM状態が復帰不能

- MSX1版は安定

- MSX2版は共通パレットのみ復元  
  → ゲーム中のMulti-Windowメニュー（[RETURN]またはトリガ2で開くもの）を閉じる時に  
  パレットが復元される。

- ゲーム中以外の保存が不安定。  
  タイトルデモ/エンディングへの復帰は画面がおかしくなり、暴走の可能性あり。

- 1chipMSXのクロックアップモードでMSX2版を動かしている場合、  
  しばらくすると暴走する模様。  
  このツールが原因かどうかは不明（VDP操作に失敗する？）

MSX2版のパレット仕様や中断・再開の制約など技術的な詳細は [README_HYDLIDE3_Details.md](README_HYDLIDE3_Details.md) を参照してください。

----

## HYD3CHAR.BAS : キャラクターデータ改造ツール

`HYD3CHAR.BAS`はゲーム中のRAMのワークエリアを書き換えるものなので、
一度ゲームを実行してからRAMの状態を維持してBASICに戻る必要があります。

そのため、`HYDLIDE3.BAS`と連携して使用する形になっています。

※ 重いのでターボR推奨

### 手順

1. （あれば）PAC/FMPACを挿し、**ハイドライド3のカートリッジは挿さず**にMSX本体の電源投入
2. `RUN"HYDLIDE3.BAS"` でハイドライド3起動ツールを実行。
3. ツールが起動したらカートリッジを後挿しする。
4. **[L] LOAD CHARACTERS** または **[G] PLAY GAME**  
   ゲーム開始後、**[STOP]**→**[CTRL+@]**  
   （ゲームを中断してツールに復帰）
5. **[E] CHARA DATA EDIT** でキャラクターエディタ開始。
6. **[CTRL+STOP]** でキャラクターエディタ終了（チェックサム更新後、自動で `HYDLIDE3.BAS` が再起動する）。
7. （自動で戻らない場合のみ）`RUN"HYDLIDE3.BAS"` でハイドライド3起動ツールに戻る。
8. **[G] PLAY GAME** または、  
   **[S] SAVE CHARACTERS** → **[L] LOAD CHARACTERS**  
   で、ゲーム開始。

   - ※ **CONTINUE**の場合、編集したセーブデータは破棄されます。

   - ※ 編集したらセーブ推奨。  
     `"HYDLIDE3.BAS"` ツールを起動したときに、  
     **[C] CONTINUE GAME** が表示されている場合は、  
     **[S] SAVE CHARACTERS** でデータセーブをし、  
     **[L] LOAD CHARACTERS** でデータロード開始。

> フリーエリアが足りなくて読み込めない場合は  
> `CLEAR 200,&HBEFF:RUN"HYD3CHAR.BAS"`

操作方法は下記の「操作」を、チェックサム計算式・パラメーターデータ宣言および各パラメータの対応アドレスは [HYD3CHAR.BAS 技術詳細](README_HYDLIDE3_Details.md#hyd3charbas-技術詳細) および [ゲームワークエリア ADDRESS MAP](README_HYDLIDE3_Details.md#ゲームワークエリア-address-map) を参照してください。

### 操作

メイン:

- **移動**：**カーソル**キー
- **選択/決定**：**RETURN**キー、**SPACE**キー
- **キャンセル**：**ESC**キー
- **キャラ変更**：`No.？`にカーソルを合わせて**BS**キーまたは**SPACE**キー（**BS**キーの場合は逆順）
- **数値**：そのまま数字入力で新規入力、**左右**キーで移動した場合は既存値の編集
- **文字編集**：ひらがな、カタカナ、英数字、**DEL**キー、**BS**キー、**左右**キー

アイテムの編集:

- **移動**：**カーソル**キー
- **アイテムの選択/決定**：**RETURN**キー
- **キャンセル/戻る**：**ESC**キー
- **使用状態**：**SPACE**キー
- **所持数**：**「N」**キー

### 注意事項

キャラクタデータの改造はRAM上のキャラクタデータワークエリアを変更するだけなので、  
PAC/FMPACのSRAMは変更されません。

**[S] SAVE CHARACTERS** して **[L] LOAD CHARACTERS** する（または **[G] PLAY GAME** で新規開始する）ことで、PACのSRAMにも保存されます。

> **【警告】**  
>
> **[C] CONTINUE GAME** や **[R] STATE LOAD** では、  
> 編集したキャラクターデータはゲームに反映されず、**編集した内容が失われます。**

----

## 技術詳細・関連資料

- **[ハイドライド3 ツール技術詳細・解析メモ（README_HYDLIDE3_Details.md）](README_HYDLIDE3_Details.md)**
  - [`HYD3CHAR.BAS` のチェックサム計算・パラメーターデータ宣言仕様](README_HYDLIDE3_Details.md#hyd3charbas-技術詳細)
  - MSX2版「中断・再開」機能とパレット復帰の技術補足
  - [ゲームワークエリア ADDRESS MAP（`$D000`–`$D103`）](README_HYDLIDE3_Details.md#ゲームワークエリア-address-map)・Class名・Item名
  - `HYDLIDE3.ASM` / `HYD3-EXP.ASM` のフックテーブル・ワークエリア・裏 RAM 連携・Bank 識別仕様
  - VDP レジスタ・MSX1風パレット・MEGA-ROM Bank・フォント・文字列・スプライト解析メモ
- **関連ツール説明書**
  - [PACセーブデータエディタ説明書（`.pac` / `.HD3` 対応）](ReadMe_hydlide3_pac_editor.md)
  - [ライブエディタ説明書（for openMSX）](ReadMe_hydlide3_live_editor.md)
