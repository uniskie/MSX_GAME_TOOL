# ファイナルファンタジーⅠ ツール・パッチ集（FC版 / MSX2版）

ファミコン（FC）版および MSX2 版『ファイナルファンタジー』向けのセーブデータエディタ、各種パッチ、解析・編集用ツール群です。

| カテゴリ           | 内容                                                              | 移動                                                                                                           |
| :----------------- | :---------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------- |
| セーブエディタ     | FC版 `.SAV` / MSX2版 `.DSK` 両対応（オンライン実行可）            | [1. セーブデータエディタ](#1-セーブデータエディタfc版--msx2版-両対応)                                          |
| MSX2版パッチ       | BGM割り当て修正 / 戦闘・マップ不具合修正 / パフォーマンス改善紹介 | [2. MSX2版 ファイナルファンタジー 推奨・自作パッチ](#2-msx2版-ファイナルファンタジー-推奨自作パッチ)           |
| 各種ツール         | openMSX用OSD / SayDos・PIC・SPR・メッセージ・IPS管理・Bz定義      | [3. 各種ツール](#3-各種ツール)                                                                                 |
| FC版パッチ・ツール | 推奨パッチベスト構成 / ROMエディタ（HakkinFF1 等）                | [4. FC版 ファイナルファンタジー 推奨パッチ・ROMエディタ](#4-fc版-ファイナルファンタジー-推奨パッチromエディタ) |
| 資料・リンク       | 同梱ドキュメント・仕様書・外部解析資料                            | [5. 関連ドキュメント・参考資料](#5-関連ドキュメント参考資料)                                                   |

---

## 1. セーブデータエディタ（FC版 / MSX2版 両対応）

オンラインから実行：  
<https://uniskie.github.io/MSX_GAME_TOOL/FF1SaveEditor/ff1_editor.html>

- **MSX2版**：ユーザーディスクイメージ（`*.DSK`）をエディタウィンドウにドロップしてください。
- **ファミコン版（FC版）**：`*.SAV` ファイルをエディタウィンドウにドロップしてください。
  - **RetroFreak** の SAV ファイルなど特殊なヘッダが付いている場合は、ヘッダを除去したファイルをドロップしてください（将来的に対応する可能性があります）。

編集が終わったら **SAVを保存** ボタンを押すと、ダウンロードフォルダに編集後のセーブデータが保存されます。

![screenshot](screenshot.png)

### 簡易ガイド

- **名前入力**：ゲーム中のフォントで使用できる文字を受け付けます。カタカナの小さい「ゥ」はゲーム中にフォントが存在しないため「ウ」に自動変換されます。アルファベットは `L`・`E`・`H`・`P` のみ入力可能です。
- **［地図］**：おまけ機能です。初期状態は簡易マップ表示ですが、ROM / DSK を読み込むとゲーム中と同様の正確なマップ表示に切り替わります。
- **パラメータ自動計算**：レベル変更時に成長テーブルに従って能力値を自動計算します。成長テーブルは Lv50 までのため、上限制限を無効にしても自動計算が有効な間は Lv50 が上限となります。
- **FC版 ROM（JP/US 自動判定）または MSX2版 DSK をドロップすると**：
  - グラフィック・成長テーブル・アイテムテーブルが読み込んだ ROM / DSK 準拠のデータに切り替わります。
  - ［地図］の拡大ビューがゲーム中のようなタイル表示になります。

![map_screenshot](map_screenshot.png)

<details>
<summary>ファイル構成とローカル実行・アイコン差し替えの補足</summary>

- [ff1_editor.html](ff1_editor.html)
- [ff1_editor_world_map.js](ff1_editor_world_map.js)（ローカル実行用の画像データ。[ff1_editor_world_map.bmp](ff1_editor_world_map.bmp) を [bmp16_to_js.py](bmp16_to_js.py) で変換）
- [ff1_editor_world_sprites.png](ff1_editor_world_sprites.png)

補足：
- オンライン環境（サーバ経由）では、`ff1_editor_world_map.js` の代わりに [ff1_editor_world_map.png](ff1_editor_world_map.png) を使用できます。
- [ff1_editor_class_icon.png](ff1_editor_class_icon.png) 相当の画像を用意して `ff1_editor_class_chr.png` として配置すると、ジョブ画像として使用されます（既定アイコンは [class_icon_to_js.py](class_icon_to_js.py) で JS 化して `ff1_editor.html` へ組み込んでいます）。

</details>

### 更新履歴（`ff1_editor.html`）

- **2026/11/17**：FC版のカヌー所持フラグを設定し忘れていた不具合を修正（MSX2版と異なり、FC版はアイテム枠とは別に所持フラグを持っています）。
- **2026/11/14**：
  - MSX2版セーブデータ保存時、装備画面での再計算時に参照される素パラメータ（力/2、素の命中率、素の回避率）を同期して書き込むように修正。
  - パラメータ自動計算時のジョブ別命中率計算（初期値およびレベルアップごとの成長値）を実機仕様に準拠した式へ修正。

---

## 2. MSX2版 ファイナルファンタジー 推奨・自作パッチ

### パフォーマンス改善パッチ（外部）

[Final Fantasy MSX Performance Patch](https://github.com/abekermsx/Final-Fantasy-MSX-Performance-Patch)

フレームレート制限の解除と速度最適化により、移動が快適になるパッチです。MSX2/2+ でも効果があり、MSX turboR ではさらに高速に動作します。VDP 処理がボトルネックになる場面は依然として処理落ちが残りますが、無改造より快適になります（メッセージ表示速度も高速化するため、ウィンドウ開閉音や戦闘メッセージ速度にやや違和感が出る場合があります）。

### 自作パッチ一覧

作成したパッチを組み合わせた各種 IPS ファイルです。お好みのものを選んで、[WinIPS](https://smblabo.web.fc2.com/) や [ips_manager.py](ips_manager.py) などで適用してください。

| パッチファイル（IPSファイル）                              | 内容                                                        |
| :--------------------------------------------------------- | :---------------------------------------------------------- |
| [FF1-1-BGM_Fix.ips](FF1-1-BGM_Fix.ips)                     | BGM割り当て修正                                             |
| [FF1-1-BugFix.ips](FF1-1-BugFix.ips)                       | 戦闘＆マップ不具合修正                                      |
| [FF1-1-BugFix_at.ips](FF1-1-BugFix_at.ips)                 | 戦闘＆マップ不具合修正 ＋ 自動ターゲット                    |
| [FF1-1-BGM_and_BugFix.ips](FF1-1-BGM_and_BugFix.ips)       | BGM割り当て修正 ＋ 戦闘＆マップ不具合修正                   |
| [FF1-1-BGM_and_BugFix_at.ips](FF1-1-BGM_and_BugFix_at.ips) | BGM割り当て修正 ＋ 戦闘＆マップ不具合修正 ＋ 自動ターゲット |

#### MSX2版 BGM割り当て修正パッチ（[FF1-1-BGM_Fix.ips](FF1-1-BGM_Fix.ips)）

MSX2版では一部ダンジョンの BGM が FC版と異なる曲になっているため、FC版準拠の BGM 割り当てに修正します。解析の詳細は [doc/ff1_msx_bgm_memo.md](doc/ff1_msx_bgm_memo.md) を参照してください。

| マップ                       | MSX2版      | FC版（修正後） |
| :--------------------------- | :---------- | :------------- |
| カオスの神殿                 | KAITEI.BGM  | KAOSS.BGM      |
| 沼の洞窟                     | MATOOYA.BGM | RANCHON.BGM    |
| ミラージュの塔               | GURUGU.BGM  | RANCHON.BGM    |
| 海底神殿                     | KAITEI.BGM  | KAOSS.BGM      |
| ラスダン（過去のカオス神殿） | KAOSS.BGM   | KAITEI.BGM     |
| 巨人の洞窟                   | KAOSS.BGM   | GURUGU.BGM     |

#### MSX2版 バグ修正パッチ（[FF1_MSX_BugFix.py](FF1_MSX_BugFix.py)）

※ 実行は python3.14.6 推奨。

```text
py FF1_MSX_BugFix.py 元DSKパス パッチ後DSKパス
```

[FC版 FF1J_BugFixes](doc/FF1J_FC_Bugfixes_jp.md) 相当の修正を、MSX2版の実情に合わせて実装したパッチです（同梱の IPS ファイルでも同等の修正を適用できます）。解析の詳細は [doc/FF1_MSX_BugFix.md](doc/FF1_MSX_BugFix.md) を参照してください。

> [!NOTE]
> **Performance Patch と併用する場合の注意**  
> Performance Patch も起動時の判定処理を置き換えているため、併用する場合は **Performance Patch を先に当ててから** 本パッチを実行してください。Performance Patch の IPS を後から当てると起動時のフリーエリア判定が上書きされて消え、フリーエリアが十分な通常環境でも以前の CTRL 起動相当の挙動に戻ります。
>
> **参考リンク**：FC版 FF1J_BugFixes → <https://www.romhacking.net/hacks/5597/>（アクセスできない場合はプライベートモードや Firefox の組み込み VPN をお試しください）

##### 修正・調整項目一覧

| 項目                     | 内容                                                                                       |
| :----------------------- | :----------------------------------------------------------------------------------------- |
| 行動順の偏り改善         | シャッフル回数を増やし（17回→64回）、初期配置による敵先制の偏りを緩和                     |
| 敵全体魔法の対象修正     | 敵の味方全体魔法（ケアルラ等）が詠唱者自身にも適用されるように修正                         |
| 戦闘後ソート修正         | 毒状態のキャラクターが戦闘後に隊列の末尾へ送られないように修正                             |
| 武器特効・弱点判定       | 武器の属性・特効判定ルーチンの不具合を解消し、特効効果を正常化                             |
| サイレス時のアイテム使用 | 沈黙状態でもアイテム（ポーションや装備品等）が使用できるように修正                         |
| 敵耐性・命中率保存       | デスペルによる敵耐性解除およびスロウ等の命中率低下が敵バッファへ保存されるように修正       |
| 敵の睡眠解除判定         | 最大HP依存（80以上は毎ターン確実に目覚める）を排し、固定確率（約10%）で目覚める判定に修正  |
| 睡眠・麻痺時の回避率     | 防御側の回避率を0にし、攻撃力1.25倍の命中判定が機能するように修正                          |
| ヒーラ効果値             | 基礎効果値を適正値（48→24）に修正                                                         |
| シェイラ効果ルーチン     | 敵全体の回避率を低下させるルーチンに修正                                                   |
| ストライ・セーバー       | ストライの効果を攻撃力UPのみに修正し、味方対象時も攻撃力・命中率が反映されるように修正     |
| 魔法防御の成長値         | ジョブID混入による過剰加算バグを解消し、ジョブごとの魔法防御成長率を適正化                 |
| 複数レベルアップ対応     | 累積経験値に応じて1回の戦闘で連続してレベルアップするように修正                            |
| 知性の魔法威力反映       | 知性ステータスが攻撃・ディア系・回復魔法の基礎威力に反映されるように修正                   |
| 毒ダメージ・敵リジェネ   | プレイヤー毒ダメージを2に正常化（最低1残る仕様は維持）し、再生持ち敵のターン回復処理を追加 |
| モンクの素手・無防具仕様 | 素手時の攻撃力（Lv×2）・ヒット数2倍・クリティカル（Lv×2）、無防具防御力（Lv）を実装      |
| 逃走判定                 | 逃走を選択したキャラクター自身のレベルと運で逃走判定を行うように修正                       |
| ガイアの妖精の泉         | 泉南側の水際（X=45〜50, Y=19）を調べた際にメッセージが出るようマップタイルを復元           |
| コテージのメッセージ     | MP回復後にセーブ確認を行うMSX2版の実動作に合わせ、表示文言を実態に沿う内容へ修正           |
| オートターゲット（任意） | `--auto-target` 指定時、味方の攻撃・単体魔法で対象が死亡している場合に生存敵を自動選択     |
| 起動時フリーエリア判定   | 起動時の CTRL キー判定を、フリーエリアが十分にあるかを直接確認する判定へ置換               |

<details>
<summary>MSX2版とFC版の主な仕様・バグ状況の違い（MSX2版で元から解消済みの項目など）</summary>

| 項目                   | FC版                                             | MSX2版                                                   | 本パッチでの対応               |
| :--------------------- | :----------------------------------------------- | :------------------------------------------------------- | :----------------------------- |
| プロテス（敵使用時）   | 敵プロテス時にROM初期値を参照し効果不発          | 敵バッファから正しく参照し防御力が正常上昇               | 修正不要（元から解消済）       |
| 追加効果（ミス時）     | 0ヒット（ミス）でも状態異常等の追加効果が発生    | ヒット数0判定があり、0ヒット時は追加効果不発             | 修正不要（元から解消済）       |
| カヌーのアイテム表示   | カヌー入手後も重要アイテム一覧に表示されない     | フラグ管理が一元化されており正常に表示                   | 修正不要（元から解消済）       |
| コテージのMPセーブ     | セーブ後にMP回復が行われるため回復分が未保存     | セーブ前にMP全回復が完了（コテージの文言のみFC版のまま） | 処理は修正不要（文言のみ対応） |
| NPC初期配置ミス        | 城の女性NPC非表示、滝の洞窟コウモリ埋没          | 女性NPCは常時表示、滝の洞窟にコウモリ未配置              | 修正不要（元から解消済）       |
| NPCの台詞変化条件      | オンラク老人が土オーブ参照、賢者の全点灯判定不備 | 水オーブ参照・4オーブ全点灯判定が実装済                  | 修正不要（元から解消済）       |
| 4大祭壇の調査判定      | 判定処理の誤りで火・風の祭壇を調べても反応なし   | 4祭壇すべて調査可能                                      | 修正不要（元から解消済）       |
| 敵パレットの不整合     | 3種類目の敵グループのカラーパレットが乱れる      | V9938 のグラフィック仕様により不整合なし                 | 修正不要（ハード仕様差）       |
| キャラバン着陸         | 砂漠のオアシスに飛空艇が着陸できる               | 同様に着陸可能（進行停止等の実害なし）                   | 仕様として維持（対象外）       |
| アイテム・魔法のID管理 | 武器・防具・各Lv魔法が独立したID体系             | 全アイテムおよび魔法が一元化された通しIDで管理           | 仕様差（パッチ動作に反映）     |
| 数値エンディアン       | 所持金・経験値がリトルエンディアン               | 所持金・経験値がビッグエンディアン（HPは共通）           | 仕様差（パッチ動作に反映）     |
| 運河開通フラグ         | 封鎖フラグ（封鎖中が1、開通時に0）               | 開通フラグ（未開通が0、開通時に1）                       | 仕様差（論理反転）             |

</details>

##### パッチ更新履歴

- **2026/11/19**（`FF1_MSX_BugFix.py`）：起動時の CTRL キー判定をフリーエリア判定へ置換するパッチを追加。起動時にフリーエリアが十分にあるかを確認し、不足時は元のメッセージを表示して停止します。
- **2026/11/15**（`FF1_MSX_BugFix.py` / バグ修正 IPS パッチ）：MP回復後にセーブ確認を行う MSX2 版の実動作に合わせ、コテージ使用時のメッセージを「ＨＰとまほうをかいふくしました！セーブもする？」へ変更。


---

## 3. 各種ツール

| ツール                                                                                                           | 対象   | 用途                                                 | 仕様・説明書                                                                              |
| :--------------------------------------------------------------------------------------------------------------- | :----- | :--------------------------------------------------- | :---------------------------------------------------------------------------------------- |
| [_ff1_battle_overlay.tcl](https://github.com/uniskie/MSX_GAME_TOOL/tree/main/FF1SaveEditor/for_openMSX/scripts/) | MSX2版 | openMSX 用リアルタイム戦闘ステータス OSD             | [説明書](ReadMe_ff1_battle_overlay.md)                                                    |
| [FFSayDosTool.py](FFSayDosTool.py)                                                                               | MSX2版 | ゲームディスク（SayDos）のファイル抽出・格納・再構築 | [仕様書](doc/FFSayDosTool_specification.md)                                               |
| [FFPicTool.py](FFPicTool.py)                                                                                     | MSX2版 | RLE圧縮画像（`.PIC`）の展開・圧縮                    | [仕様書](doc/FFPicTool_specification.md)                                                  |
| [FFSprPreview.html](FFSprPreview.html)                                                                           | MSX2版 | スプライト（`.SPR` / `BDATA.TBL`）閲覧・書き出し     | [オンライン実行](https://uniskie.github.io/MSX_GAME_TOOL/FF1SaveEditor/FFSprPreview.html) |
| [ff1_msg_list.py](ff1_msg_list.py)                                                                               | MSX2版 | 会話メッセージ一覧の抽出・出力                       | —                                                                                        |
| [ips_manager.py](ips_manager.py)                                                                                 | 共通   | IPS パッチの複数適用・合成（競合検知対応）           | —                                                                                        |
| [for_BzEditor_MSX_Custom/](for_BzEditor_MSX_Custom/)                                                             | 共通   | Binary Editor Bz - MSX Custom 用文字コード定義       | —                                                                                        |

### 各ツールの補足

- **戦闘 OSD オーバーレイ（`ff1_overlay`）**：openMSX 上で動作中の MSX2版 FF1 戦闘画面に、味方 4 人・敵最大 9 体のリアルタイムステータスを重ねて表示する Tcl スクリプトです。導入手順とコマンドは [ReadMe_ff1_battle_overlay.md](ReadMe_ff1_battle_overlay.md) を参照してください。
- **FFSayDos ファイルマネージャ（[FFSayDosTool.py](FFSayDosTool.py)）**：MSX2版 FF1 の独自ファイルシステム「SayDos」の抽出・再構築を行います。ゲーム本体はファイルIDで参照する通常ファイル群に加え、コード内のファイルID上限（1バイト管理）を超える敵キャラグラフィック等を `BATTLE.COM` 内の独自セクタリストで直接管理しているため、本ツールではこれらも統合して扱います。
- **画像圧縮展開ツール（[FFPicTool.py](FFPicTool.py)）**：ディスク内の RLE 圧縮画像（`.PIC`）を編集可能な PNG/BMP/バイナリへ展開し、再圧縮します。
- **スプライトプレビューツール（[FFSprPreview.html](FFSprPreview.html)）**：`.SPR` ファイルおよび `BDATA.TBL` 末尾のスプライトデータをブラウザ上で閲覧・画像出力します（ファイル種別に応じてパレットを自動切替）。
- **メッセージ抽出ツール（[ff1_msg_list.py](ff1_msg_list.py)）**：DSK や `MESSAGE.VEC`＋`MESSAGE.MSG` から会話メッセージ一覧を出力します（オプション詳細は `-h` を参照）。
  ```text
  python ff1_msg_list.py ゲームDSKパス -o messages.txt
  ```
- **IPS パッチツール（[ips_manager.py](ips_manager.py)）**：複数の IPS ファイルを指定順に合成、または ROM/DSK へ一括適用します（既定では競合時に警告を表示して後行優先で上書き。オプション詳細は `-h` を参照）。
  ```text
  python ips_manager.py patch1.ips patch2.ips -o merged.ips
  python ips_manager.py -t target.nes patch1.ips patch2.ips -o patched.nes
  ```
- **Binary Editor Bz - MSX Custom 用エンコード定義**：[Binary Editor Bz - MSX Custom](https://github.com/uniskie/MSX_MISC_TOOLS/tree/main/BinaryEditorBz_for_MSX) の「ツール」→「カスタムエンコードの編集」から開くフォルダへ、`for_BzEditor_MSX_Custom/` 内の `FF1.def`、`FF1_oped_FC.def`、`FF1_oped_MSX.def` をコピーして使用します。

---

## 4. FC版 ファイナルファンタジー 推奨パッチ・ROMエディタ

### 推奨パッチ（ベスト構成：`FF1J_BugFixes+MinFixPlus`）

日本版無改造 ROM に適用でき、オリジナルの雰囲気を保ちつつ主要な不具合修正と快適化を両立できるおすすめの組み合わせです。その他の構成例（最小修正版 `MinFix` や個別パッチの対応表）は [doc/FF1_FC_Patch_memo.md](doc/FF1_FC_Patch_memo.md) にまとめています。

- **入手先**：
  - [FF1J BugFixes](https://www.romhacking.net/hacks/5597/)（`FF1J_BugFixes.ips` / 日本語訳：[doc/FF1J_FC_Bugfixes_jp.md](doc/FF1J_FC_Bugfixes_jp.md)）
  - [アキラナオルの部屋](https://akiranaoru.web.fc2.com/#ff1)（各種修正＆便利パッチ集）
- **構成内容**：
  - `FF1J_BugFixes` ＋ `FINAL_FANTASY1_COTTAGE` / `OMISE` / `KOUGEKI`（不具合修正補完）
  - `FINAL_FANTASY1_UMI` / `KAIWA` / `STATUS` / `MENU` / `B_DASH` / `SENTOUSPEEDx4`（利便性向上）

#### IPS 合成と ROM 適用例

```text
python ips_manager.py FF1J_BugFixes.ips FINAL_FANTASY1_COTTAGE.ips FINAL_FANTASY1_OMISE.ips FINAL_FANTASY1_KOUGEKI.ips FINAL_FANTASY1_UMI.ips FINAL_FANTASY1_KAIWA.ips FINAL_FANTASY1_STATUS.ips FINAL_FANTASY1_MENU.ips FINAL_FANTASY1_B_DASH.ips FINAL_FANTASY1_SENTOUSPEEDx4.ips -o FF1J_BugFixes+MinFixPlus.ips
python ips_manager.py -t ファイナルファンタジー.NES FF1J_BugFixes+MinFixPlus.ips -o "ファイナルファンタジー_BugFixes+MinFixPlus.NES"
```

> [!TIP]
> **EASY パッチと併用する場合**  
> エミュレータでは ROM ファイル名ごとにセーブデータ（`.SAV`）が分かれるため、EASY パッチのみを当てた `ファイナルファンタジーEASY.NES` を用意し、Nestopia や RetroFreak などの実行時 IPS 適用機能で `FF1J_BugFixes+MinFixPlus.ips` を読み込むと、通常版と EASY 版でセーブデータを分けられます。

---

### ROM エディタ（日本版 ROM 対応設定）

#### HakkinFF1（推奨）

<https://HakkinFF1.digitaldreamers.org/index.html>

**FFHackSterEX** をベースに改良された ROM エディタで、マップ編集などの機能も正常に動作します。そのままでは日本語版 ROM のアドレス差異により Armor / Weapon / Magic エディタがエラーになるため、プロジェクト作成後に [for_HakkinFF1/FinalFantasy1.ff1d](for_HakkinFF1/FinalFantasy1.ff1d) を `(プロジェクト名).ff1d` へリネームしてプロジェクトフォルダに上書きしてください。修正点の詳細は [for_HakkinFF1/HakkinFF1_for_JP_ROM.md](for_HakkinFF1/HakkinFF1_for_JP_ROM.md) を参照してください。

#### FFHackSterEX（※非推奨）

<https://ffhacksterex.digitaldreamers.org/>

旧世代の UI のまま開発が停止しており、一部機能でエラー終了するため **HakkinFF1** の利用を推奨します。日本語版 ROM で使用する場合は、プロジェクト作成後に [for_FFHackSterEX/](for_FFHackSterEX/) 内の `FinalFantasy1.dte.tbl`・`FinalFantasy1.std.tbl`（Shift_JIS）・`FinalFantasy1.values` をプロジェクト名に合わせてリネームし上書きしてください（パスに日本語を含めないこと。動作不安定な場合は同フォルダ内の `vs2019` / `v141_xp` 向けビルドをお試しください）。

---

## 5. 関連ドキュメント・参考資料

### 同梱ドキュメント一覧（`doc/`）

| 資料                                                                                             | 内容                                           |
| :----------------------------------------------------------------------------------------------- | :--------------------------------------------- |
| [doc/FF1_MSX_BugFix.md](doc/FF1_MSX_BugFix.md)                                                   | MSX2版 バグ修正パッチの技術仕様・変更箇所一覧  |
| [doc/ff1_msx_bgm_memo.md](doc/ff1_msx_bgm_memo.md)                                               | MSX2版 BGM割り当てとタイルセット対応解析メモ   |
| [doc/FFSayDosTool_specification.md](doc/FFSayDosTool_specification.md)                           | MSX2版 SayDos ファイルシステム技術仕様書       |
| [doc/FFPicTool_specification.md](doc/FFPicTool_specification.md)                                 | MSX2版 PIC 画像フォーマット技術仕様書          |
| [doc/ff1_editor_readrom_fc_and_msx.md](doc/ff1_editor_readrom_fc_and_msx.md)                     | FC版 ROM・MSX2版 DSK・セーブデータ構造比較資料 |
| [doc/FF1_FC_Patch_memo.md](doc/FF1_FC_Patch_memo.md)                                             | FC版 推奨パッチ詳細と構成別作成手順            |
| [doc/FF1J_FC_Bugfixes_jp.md](doc/FF1J_FC_Bugfixes_jp.md)                                         | FC版 FF1J BugFixes ドキュメント日本語訳        |
| [doc/ファイナルファンタジー1 早見表.md](doc/ファイナルファンタジー1%20早見表.md)                 | FC版 武器・防具・魔法・アイテム早見表          |
| [doc/ファイナルファンタジー1 基礎データ詳細.md](doc/ファイナルファンタジー1%20基礎データ詳細.md) | FC版 基礎データ・計算式・バグ影響詳細          |

### 外部参考資料

- **FC版 解析資料**
  - [Data Crystal - Final Fantasy](https://datacrystal.tcrf.net/wiki/Final_Fantasy)
  - [FFHacksterEX](https://ffhacksterex.digitaldreamers.org/)（[GitHub](https://github.com/ffhacksterex/FFHacksterEx/tree/v0.9.8.2-beta)）
  - [HakkinFF1](https://hakkinff1.digitaldreamers.org/index.html)
- **MSX2版 解析資料**
  - [Final Fantasy MSX Performance Patch](https://github.com/abekermsx/Final-Fantasy-MSX-Performance-Patch)
  - [Final Fantasy MSX2 Gfx De-Compressor](https://github.com/romh-acking/final-fantasy-msx2-de-compressor)
  - [Final Fantasy MSX2 SayDos tool](https://github.com/romh-acking/final-fantasy-msx2-say-dos-tool/tree/master)
