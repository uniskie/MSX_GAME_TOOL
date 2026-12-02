# _hydlide3_live_editor.tcl
# Hydlide 3 live character editor (openMSX Tcl HTTP server)
#
# Placement:
#   $::env(OPENMSX_USER_DATA)/scripts/_hydlide3_live_editor.tcl
#   $::env(OPENMSX_USER_DATA)/scripts/hydlide3_live_editor.html
#
# Registration (lazy_add_private.tcl):
#   register_lazy "_hydlide3_live_editor.tcl" {hydlide3_live_editor}

namespace eval hydlide3_live_editor {

    # 再読み込み時に既存サーバがあれば安全に停止
    if {[info exists server_sock] && $server_sock ne ""} {
        catch {stop}
    }

    variable html_path   [file join $::env(OPENMSX_USER_DATA) scripts "hydlide3_live_editor.html"]
    variable server_sock ""
    variable listen_port 8765
    variable pump_id     ""
    variable pump_sec    0.03
    variable clients
    array set clients {}

    # 対象RAMベースアドレス (MSX1/MSX2 共通)
    # CHAR_BASE: プレイ中キャラクタ領域 D004H-D103H (256バイト)
    # SYS_BASE : 基本設定領域          D000H-D003H (4バイト)
    # WORK_BASE: 共通一時ワーク領域    DABEH-DAD6H (25バイト)
    variable CHAR_BASE 0xD004
    variable SYS_BASE  0xD000
    variable WORK_BASE 0xDABE
    variable WORK_LEN  25

    # 書き込み許可ホワイトリスト
    # sys: 0=D000(BGM抑止), 1=D001(言語), 3=D003(スピード) ※2=D002(予約)は除外
    variable ALLOWED_SYS  {0 1 3}
    # work (DABEH相対):
    #   1=DABF(無敵残り分), 14=DACC(悪怪物撃破数), 15=DACD(昼夜区分),
    #  16=DACE(防衛残り分), 17=DACF(攻撃残り分), 18=DAD0(ランプ点灯), 19=DAD1(VIP回数)
    variable ALLOWED_WORK {1 14 15 16 17 18 19}

    # --- ヘルプ・about・Tab補完 ---
    set_help_proc hydlide3_live_editor [namespace code help_proc]
    set_tabcompletion_proc hydlide3_live_editor [namespace code tab_complete]

    proc help_proc {args} {
        switch -- [lindex $args 1] {
            "start" {
                return {Start the Hydlide 3 live character editor HTTP server.
Syntax:
  hydlide3_live_editor start [port]

Details:
  - Listens on 127.0.0.1 only (default port: 8765, valid range: 1024-65535).
  - Copies the editor URL to the OS clipboard automatically.
  - Open http://127.0.0.1:<port>/ in your browser to edit active RAM.}
            }
            "open" {
                return {Start the HTTP server (if not running) and open the editor in the default browser.
Syntax:
  hydlide3_live_editor open [port]

Details:
  - If the server is stopped, starts it on [port] (default: 8765) first.
  - Copies the URL to the OS clipboard and launches the default browser.
  - If already running, opens the currently active URL.}
            }
            "stop" {
                return {Stop the Hydlide 3 live character editor HTTP server and close all connections.
Syntax:
  hydlide3_live_editor stop}
            }
            "status" {
                return {Show current server status, listening URL, and HTML file availability.
Syntax:
  hydlide3_live_editor status}
            }
            "about" {
                return {Show script information, target RAM addresses, and configuration paths.
Syntax:
  hydlide3_live_editor about}
            }
            "help" {
                return {Show help for hydlide3_live_editor or a specific subcommand.
Syntax:
  hydlide3_live_editor help [start|open|stop|status|about|help]}
            }
            default {
                return {Live RAM character editor for Hydlide 3 (MSX1/MSX2) via local HTTP server and browser UI.
Reads and patches active character RAM (D004H-D103H), system settings (D000H-D003H),
and common live work flags (DABFH, DACCH-DAD1H) in real time.

Syntax:
  hydlide3_live_editor start [port]   Start local HTTP server (default port: 8765)
  hydlide3_live_editor open [port]    Start server if needed and open UI in browser
  hydlide3_live_editor stop           Stop HTTP server
  hydlide3_live_editor status         Show server status and HTML path
  hydlide3_live_editor about          Show script information
  hydlide3_live_editor help [subcmd]  Show help for a subcommand

Notes:
  - Both 'start' and 'open' copy the URL to the clipboard automatically.
  - To copy any command output from the openMSX console, use:
      set_clipboard_text [hydlide3_live_editor status]

Keywords: hydlide3, hydlide 3, live editor, cheat, ram, save, status, http, browser}
            }
        }
    }

    proc tab_complete {args} {
        set subcmds {start open stop status about help}
        if {[llength $args] == 2} {
            return $subcmds
        }
        if {[llength $args] == 3 && [lindex $args 1] eq "help"} {
            return $subcmds
        }
        return {}
    }

    proc validate_port {port} {
        if {![string is integer -strict $port] || $port < 1024 || $port > 65535} {
            error "Invalid port number '$port'. Please specify an integer between 1024 and 65535."
        }
    }

    proc copy_url_to_clipboard {url} {
        if {[info commands set_clipboard_text] ne ""} {
            if {![catch {set_clipboard_text $url}]} {
                return 1
            }
        }
        return 0
    }

    # --- メインコマンド ---
    proc hydlide3_live_editor {{subcmd ""} args} {
        switch -- $subcmd {
            "start" {
                set port 8765
                if {[llength $args] >= 1} {
                    set port [lindex $args 0]
                    validate_port $port
                }
                return [start $port]
            }
            "open" {
                set port 8765
                set port_specified 0
                if {[llength $args] >= 1} {
                    set port [lindex $args 0]
                    validate_port $port
                    set port_specified 1
                }
                return [open_browser $port $port_specified]
            }
            "stop" {
                return [stop]
            }
            "status" {
                return [status]
            }
            "about" {
                return [about_text]
            }
            "help" {
                return [help_proc hydlide3_live_editor [lindex $args 0]]
            }
            "" {
                return [help_proc hydlide3_live_editor]
            }
            default {
                error "Unknown subcommand '$subcmd'. Available: start, open, stop, status, about, help"
            }
        }
    }

    proc about_text {} {
        variable html_path
        set exists [expr {[file exists $html_path] ? "found" : "MISSING"}]
        return "Hydlide 3 Live Character Editor for openMSX\nTarget RAM : D004H-D103H (256B) + D000H-D003H (sys) + DABEH-DAD6H (common work)\nUI HTML    : $html_path ($exists)\nBind Addr  : 127.0.0.1 (local only)\nCommands   : hydlide3_live_editor {start|open|stop|status|about|help}"
    }

    # --- サーバ制御 ---
    proc start {{port 8765}} {
        variable server_sock
        variable listen_port
        variable html_path

        if {$server_sock ne ""} {
            set url "http://127.0.0.1:${listen_port}/"
            set copied [copy_url_to_clipboard $url]
            set note [expr {$copied ? " (URL copied to clipboard)" : ""}]
            return "Already running at $url$note\nUse 'hydlide3_live_editor stop' to stop, or 'hydlide3_live_editor open' to launch browser."
        }
        if {![file exists $html_path]} {
            error "UI HTML file not found: $html_path\nPlace hydlide3_live_editor.html in \$OPENMSX_USER_DATA/scripts/."
        }
        if {[catch {socket -server [namespace code on_accept] -myaddr 127.0.0.1 $port} sock]} {
            error "Failed to listen on 127.0.0.1:${port}: $sock\nTry another port: hydlide3_live_editor start <port>"
        }

        set server_sock $sock
        set listen_port $port
        schedule_pump

        set url "http://127.0.0.1:${listen_port}/"
        set copied [copy_url_to_clipboard $url]
        set note [expr {$copied ? " (URL copied to clipboard)" : ""}]
        return "Hydlide 3 live editor started: $url$note\nUse 'hydlide3_live_editor open' to launch browser, or 'hydlide3_live_editor stop' to stop."
    }

    proc open_browser {{port 8765} {port_specified 0}} {
        variable server_sock
        variable listen_port

        set extra_note ""
        if {$server_sock eq ""} {
            start $port
        } elseif {$port_specified && $port != $listen_port} {
            set extra_note "\nNote: Server is already running on port ${listen_port} (stop first to change port)."
        }

        set url "http://127.0.0.1:${listen_port}/"
        set copied [copy_url_to_clipboard $url]
        set clip_note [expr {$copied ? " (URL copied to clipboard)" : ""}]

        set err ""
        switch -- $::tcl_platform(platform) {
            "windows" {
                catch {exec cmd /c start "" $url &} err
            }
            "unix" {
                if {$::tcl_platform(os) eq "Darwin"} {
                    catch {exec open $url &} err
                } else {
                    catch {exec xdg-open $url &} err
                }
            }
            default {
                return "Server is running at $url$clip_note\nPlease open this URL in your browser manually.$extra_note"
            }
        }

        if {$err ne ""} {
            return "Server is running at $url$clip_note\nCould not launch browser automatically ($err). Please open the URL manually.$extra_note"
        }
        return "Opened Hydlide 3 live editor in browser: $url$clip_note$extra_note"
    }

    proc stop {} {
        variable server_sock
        variable listen_port
        variable pump_id
        variable clients

        if {$pump_id ne ""} {
            catch {after cancel $pump_id}
            set pump_id ""
        }
        foreach key [array names clients *,buf] {
            set s [string range $key 0 end-4]
            close_client $s
        }
        if {$server_sock ne ""} {
            catch {close $server_sock}
            set server_sock ""
            return "Hydlide 3 live editor stopped (was listening on 127.0.0.1:${listen_port})."
        }
        return "Hydlide 3 live editor is not running."
    }

    proc status {} {
        variable server_sock
        variable listen_port
        variable html_path
        variable clients
        set exists [expr {[file exists $html_path] ? "found" : "MISSING"}]
        set conns [llength [array names clients *,buf]]
        if {$server_sock eq ""} {
            return "Status : Stopped\nHTML   : $html_path ($exists)\nStart  : hydlide3_live_editor open"
        }
        return "Status : Running (active keep-alive sockets: $conns)\nURL    : http://127.0.0.1:${listen_port}/\nHTML   : $html_path ($exists)\nStop   : hydlide3_live_editor stop"
    }

    proc schedule_pump {} {
        variable server_sock
        variable pump_id
        variable pump_sec
        if {$server_sock eq ""} return
        if {$pump_id ne ""} {
            catch {after cancel $pump_id}
            set pump_id ""
        }
        set pump_id [after realtime $pump_sec [namespace code pump]]
    }

    proc pump {} {
        variable server_sock
        variable pump_id
        variable clients

        set pump_id ""
        if {$server_sock eq ""} return

        schedule_pump
        catch {update}

        catch {
            set now [clock milliseconds]
            foreach key [array names clients *,ts] {
                set sock [string range $key 0 end-3]
                set idle_ms [expr {$now - $clients($key)}]
                set has_partial [expr {[info exists clients($sock,buf)] && $clients($sock,buf) ne ""}]
                if {($has_partial && $idle_ms > 5000) || ($idle_ms > 60000)} {
                    close_client $sock
                }
            }
        }
    }

    proc on_accept {sock addr port} {
        variable clients
        fconfigure $sock -translation binary -buffering full -blocking 0
        set clients($sock,buf) ""
        set clients($sock,ts)  [clock milliseconds]
        fileevent $sock readable [list [namespace current]::on_readable $sock]
    }

    proc close_client {sock} {
        variable clients
        catch {fileevent $sock readable {}}
        catch {close $sock}
        unset -nocomplain clients($sock,buf)
        unset -nocomplain clients($sock,ts)
    }

    proc on_readable {sock} {
        variable clients
        if {![info exists clients($sock,buf)]} {
            close_client $sock
            return
        }
        if {[catch {read $sock 16384} chunk]} {
            close_client $sock
            return
        }
        if {$chunk eq ""} {
            if {[eof $sock]} {
                close_client $sock
            }
            return
        }

        append clients($sock,buf) $chunk
        set clients($sock,ts) [clock milliseconds]

        if {[string length $clients($sock,buf)] > 65536} {
            send_response $sock 413 "Payload Too Large" "text/plain; charset=utf-8" "Payload Too Large" 0
            close_client $sock
            return
        }

        while {1} {
            if {![info exists clients($sock,buf)]} return
            set buf $clients($sock,buf)
            set header_end [string first "\r\n\r\n" $buf]
            if {$header_end < 0} break

            set header_part [string range $buf 0 [expr {$header_end - 1}]]
            set body_part   [string range $buf [expr {$header_end + 4}] end]

            set content_length 0
            if {[regexp -nocase -line {^Content-Length:\s*(\d+)} $header_part -> clen]} {
                set content_length $clen
            }
            if {[string length $body_part] < $content_length} break

            set body_exact [string range $body_part 0 [expr {$content_length - 1}]]
            set clients($sock,buf) [string range $body_part $content_length end]
            set first_line [lindex [split $header_part "\r\n"] 0]

            set keep_alive 1
            if {[regexp {HTTP/1\.0} $first_line] && ![regexp -nocase -line {^Connection:.*keep-alive} $header_part]} {
                set keep_alive 0
            }
            if {[regexp -nocase -line {^Connection:.*close} $header_part]} {
                set keep_alive 0
            }

            if {[catch {handle_request $sock $first_line $body_exact $keep_alive} err]} {
                if {![send_json $sock 500 "Internal Server Error" [format {{"ok":false,"error":"%s"}} [json_escape $err]] $keep_alive]} {
                    close_client $sock
                    return
                }
            }

            if {!$keep_alive} {
                close_client $sock
                return
            }
            if {![info exists clients($sock,buf)] || $clients($sock,buf) eq ""} break
        }
    }

    proc handle_request {sock request_line body keep_alive} {
        variable html_path

        if {![regexp {^([A-Z]+)\s+([^\s?]+)} $request_line -> method path]} {
            send_response $sock 400 "Bad Request" "text/plain; charset=utf-8" "Bad Request" 0
            return
        }

        if {$method eq "GET" && ($path eq "/" || $path eq "/index.html")} {
            if {![file exists $html_path]} {
                send_response $sock 404 "Not Found" "text/plain; charset=utf-8" "HTML not found: $html_path" $keep_alive
                return
            }
            set fd [open $html_path r]
            fconfigure $fd -translation binary
            set html_bytes [read $fd]
            close $fd
            send_response_raw $sock 200 "OK" "text/html; charset=utf-8" $html_bytes $keep_alive
            return
        }

        if {$method eq "GET" && $path eq "/api/state"} {
            if {[catch {read_state_json} json]} {
                send_json $sock 503 "Service Unavailable" [format {{"ok":false,"error":"%s"}} [json_escape $json]] $keep_alive
                return
            }
            send_json $sock 200 "OK" $json $keep_alive
            return
        }

        if {$method eq "POST" && $path eq "/api/patch"} {
            if {[catch {apply_patch_json $body} json]} {
                send_json $sock 400 "Bad Request" [format {{"ok":false,"error":"%s"}} [json_escape $json]] $keep_alive
                return
            }
            send_json $sock 200 "OK" $json $keep_alive
            return
        }

        if {$method eq "POST" && $path eq "/api/pause"} {
            if {![regexp {"paused"\s*:\s*(true|false)} $body -> val]} {
                send_json $sock 400 "Bad Request" {{"ok":false,"error":"invalid pause payload"}} $keep_alive
                return
            }
            set ::pause $val
            set paused_json [expr {[string is true -strict $::pause] ? "true" : "false"}]
            send_json $sock 200 "OK" [format {{"ok":true,"paused":%s}} $paused_json] $keep_alive
            return
        }

        send_response $sock 404 "Not Found" "text/plain; charset=utf-8" "Not Found" $keep_alive
    }

    proc read_state_json {} {
        variable CHAR_BASE
        variable SYS_BASE
        variable WORK_BASE
        variable WORK_LEN

        set ram {}
        for {set i 0} {$i < 256} {incr i} {
            lappend ram [peek [expr {$CHAR_BASE + $i}]]
        }

        set sys {}
        for {set i 0} {$i < 4} {incr i} {
            lappend sys [peek [expr {$SYS_BASE + $i}]]
        }

        set work {}
        for {set i 0} {$i < $WORK_LEN} {incr i} {
            lappend work [peek [expr {$WORK_BASE + $i}]]
        }

        set paused [expr {[info exists ::pause] && [string is true -strict $::pause] ? "true" : "false"}]

        return [format {{"ok":true,"ram":[%s],"sys":[%s],"work":[%s],"paused":%s}} \
            [join $ram ","] [join $sys ","] [join $work ","] $paused]
    }

    proc extract_pair_list {body key} {
        set pat [format {"%s"\s*:\s*\[(\s*(?:\[\s*\d+\s*,\s*\d+\s*\](?:\s*,\s*\[\s*\d+\s*,\s*\d+\s*\])*)?\s*)\]} $key]
        if {![regexp -- $pat $body -> inner]} {
            return {}
        }
        return [regexp -all -inline {\[\s*(\d+)\s*,\s*(\d+)\s*\]} $inner]
    }

    proc apply_patch_json {body} {
        variable CHAR_BASE
        variable SYS_BASE
        variable WORK_BASE
        variable ALLOWED_SYS
        variable ALLOWED_WORK

        set ram_pairs  [extract_pair_list $body "patches"]
        set sys_pairs  [extract_pair_list $body "sysPatches"]
        set work_pairs [extract_pair_list $body "workPatches"]

        set applied 0

        foreach {_ off val} $ram_pairs {
            if {$off < 0 || $off > 255 || $val < 0 || $val > 255} {
                error "RAM patch out of range: offset=$off value=$val"
            }
            poke [expr {$CHAR_BASE + $off}] $val
            incr applied
        }

        foreach {_ off val} $sys_pairs {
            if {[lsearch -exact $ALLOWED_SYS $off] < 0} {
                error "Sys patch offset not allowed: offset=$off"
            }
            if {$val < 0 || $val > 255} {
                error "Sys patch value out of range: offset=$off value=$val"
            }
            if {$off == 1 && $val > 2} {
                error "Language value out of range (0-2): $val"
            }
            if {$off == 3 && $val > 15} {
                error "Speed value out of range (0-15): $val"
            }
            poke [expr {$SYS_BASE + $off}] $val
            incr applied
        }

        foreach {_ off val} $work_pairs {
            if {[lsearch -exact $ALLOWED_WORK $off] < 0} {
                error "Work patch offset not allowed: offset=$off"
            }
            if {$val < 0 || $val > 255} {
                error "Work patch value out of range: offset=$off value=$val"
            }
            if {$off == 15 && $val > 2} {
                error "Day/Night value out of range (0-2): $val"
            }
            if {$off == 18 && $val > 1} {
                error "Lamp state value out of range (0-1): $val"
            }
            poke [expr {$WORK_BASE + $off}] $val
            incr applied
        }

        if {$applied == 0} {
            error "No patches provided"
        }

        return [read_state_json]
    }

    proc send_json {sock code reason json {keep_alive 1}} {
        return [send_response $sock $code $reason "application/json; charset=utf-8" $json $keep_alive]
    }

    proc send_response {sock code reason content_type body_str {keep_alive 1}} {
        set body_bytes [encoding convertto utf-8 $body_str]
        return [send_response_raw $sock $code $reason $content_type $body_bytes $keep_alive]
    }

    proc send_response_raw {sock code reason content_type body_bytes {keep_alive 1}} {
        set len [string length $body_bytes]
        set conn_hdr [expr {$keep_alive ? "keep-alive" : "close"}]
        set resp "HTTP/1.1 $code $reason\r\n"
        append resp "Content-Type: $content_type\r\n"
        append resp "Content-Length: $len\r\n"
        append resp "Cache-Control: no-store\r\n"
        append resp "Connection: $conn_hdr\r\n"
        if {$keep_alive} {
            append resp "Keep-Alive: timeout=60, max=1000\r\n"
        }
        append resp "\r\n"
        append resp $body_bytes

        if {[catch {
            fconfigure $sock -blocking 1
            puts -nonewline $sock $resp
            flush $sock
            fconfigure $sock -blocking 0
        }]} {
            close_client $sock
            return 0
        }
        return 1
    }

    proc json_escape {str} {
        return [string map {\\ \\\\ \" \\\" \n \\n \r \\r \t \\t} $str]
    }

    namespace export hydlide3_live_editor
}

namespace import hydlide3_live_editor::*
