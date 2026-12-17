## ブラウザで動作するツール

### ハイドライド3 向け

- [**MSX1/2版 ハイドライド3 PACセーブデータエディタ**](./MEGA_UTIL/html/hydlide3_pac_editor.html)  
  [説明書](./MEGA_UTIL/ReadMe_hydlide3_pac_editor.md)

- [**MSX1/2版 ハイドライド3 リアルタイム パラメーターモニタ&エディタ**](./MEGA_UTIL/ReadMe_hydlide3_live_editor.md)  
  **※ openMSXで実行中のハイドライド3をスクリプトを経由してブラウザ上でリアルタイムにパラメーター表示＆編集が可能**

- [**MSX1/2版 ハイドライド3 マップビューアー**](./MEGA_UTIL/html/hydlide3_map_viewer.html)  
  [説明書](./MEGA_UTIL/ReadMe_hydlide3_map_viewer.md)

- [**MSX2版 ハイドライド3 ビットマップビューアー**](./MEGA_UTIL/html/hydlide3_bitmap_viewer.html)  
  [説明書](./MEGA_UTIL/ReadMe_hydlide3_bitmap_viewer.md)

- [**MSX1/2版 ハイドライド3 スプライトビューアー**](./MEGA_UTIL/html/hydlide3_sprite_viewer.html)  
  [説明書](./MEGA_UTIL/ReadMe_hydlide3_sprite_viewer.md)

### ファイナルファンタジー 向け

- [**FC版/MSX2版 ファイナルファンタジー セーブデータエディタ**](./FF1SaveEditor/ff1_editor.html)

- [**MSX2版 ファイナルファンタジー スプライト表示ツール**](./FF1SaveEditor/FFSprPreview.html)

## openMSX用スクリプト

- [**MSX2版 ファイナルファンタジー 戦闘OSDオーバーレイ**](./FF1SaveEditor/FF1ReadMe_ff1_battle_overlay.md)

## 記事一覧

## ドキュメント一覧

{% assign dirs_str = "" %}
{% for p in site.pages %}
{% if p.path contains ".md" and p.url != page.url and p.dir %}
{% assign dirs_str = dirs_str | append: p.dir | append: "|" %}
{% endif %}
{% endfor %}
{% if dirs_str != "" %}
{% assign dirs = dirs_str | split: "|" | uniq | sort %}
{% for d in dirs %}
{% if d != "" %}
{% if d == "/" %}
### トップ階層
{% else %}
### {{ d | remove_first: "/" }}
{% endif %}
{% for p in site.pages %}
{% if p.path contains ".md" and p.url != page.url and p.dir == d %}
- [{{ p.title | default: p.name }}]({{ p.url | relative_url }})
{% endif %}
{% endfor %}
{% endif %}
{% endfor %}
{% endif %}

## リポジトリ

<https://github.com/uniskie/MSX_GAME_TOOL/tree/main>

by uniskie 2002-2026