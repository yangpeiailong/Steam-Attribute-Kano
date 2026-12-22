# Keep the Steam collectors alive without a human at the keyboard.
#
# Why: on 2025-12-17 stream B crashed after four consecutive connection drops and
# stream A vanished at 01:35 with no error line at all (machine slept, most
# likely). On 2025-12-18 at 15:08 all three processes died in the same minute
# with no reboot and no sleep event: they were children of an assistant tool
# session, and the whole tree was reaped when that session was torn down. So the
# collectors are now started from a scheduled task, which owns them instead.
#
# Run with -Once for a single reconcile pass; Task Scheduler calls it every five
# minutes. Without -Once it loops forever (useful when started by hand).

param([switch]$Once)

$ErrorActionPreference = 'Continue'
$code = 'D:\BaiduSyncdisk\pythonwork\paper2026\Steam_Attribute_Kano_Code\steam_collect_cells_v03.py'
# Absolute path on purpose: under Task Scheduler "python" may resolve to nothing,
# or to the assistant's own bundled runtime whose folder changes on updates. The
# collector only needs the standard library, so system Python is the safe choice.
$pythonExe = 'C:\Python312\python.exe'
$root = 'D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research\Paper_B_Attribute_Kano'
$out  = "$root\data\raw_full_2023Q3_2026Q4"
$logs = "$root\logs"
$stop = "$logs\STOP_COLLECTION"
$wd   = "$logs\watchdog.log"

$groupA = '2358720:BlackMythWukong,4115450:PhantomBladeZero,1086940:BaldursGate3,1245620:EldenRing,1174180:RDR2,553850:Helldivers2,1623730:Palworld,105600:Terraria,413150:StardewValley,367520:HollowKnight,1091500:Cyberpunk2077'
$groupB = '292030:Witcher3,1771300:KCD2,814380:Sekiro,990080:HogwartsLegacy,275850:NoMansSky,289070:Civ6,1145360:Hades,255710:CitiesSkylines,427520:Factorio,108600:Zomboid,294100:RimWorld'

# 2026-12-21: 收尾阶段把 zh_a 剩下的三款拆成两条流并行跑，否则一个进程要按顺序
# 啃完星露谷（差 1 条）、空洞骑士（4.8 万）、赛博朋克2077（9.6 万），多等两三个
# 坏窗口。已完成的格子靠 meta 的 done 标记直接跳过，所以重复列出不会重采。
$zhATail = '413150:StardewValley,367520:HollowKnight'
$zhA2     = '1091500:Cyberpunk2077'

function Write-Log($message) {
    "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $message" |
        Out-File -Append -Encoding utf8 $wd
}

function Test-StreamAlive($tag) {
    $found = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like '*steam_collect_cells_v03.py*' -and
                       $_.CommandLine -like "*--tag $tag*" }
    return ($found.Count -gt 0)
}

function Start-Stream($tag, $appids, $language, $delay) {
    Write-Log "starting $tag"
    Start-Process -FilePath $pythonExe -ArgumentList @(
        $code, '--out-root', $out, '--appids', $appids, '--language', $language,
        '--start-quarter', '2023Q3', '--end-quarter', '2026Q4', '--cap', '0',
        '--delay', $delay, '--doh', '--tag', $tag, '--log', "$logs\full_$tag.log"
    ) -WindowStyle Hidden
}

if ($Once) {
    # single pass: Task Scheduler re-invokes every five minutes
    if (-not (Test-Path $stop)) {
        if (-not (Test-StreamAlive 'en_a') -and -not (Test-Path "$out\_DONE_en_a.txt")) { Start-Stream 'en_a' $groupA 'english' '0.6' }
        if (-not (Test-StreamAlive 'en_b') -and -not (Test-Path "$out\_DONE_en_b.txt")) { Start-Stream 'en_b' $groupB 'english' '1.0' }
        $enDone = (Test-Path "$out\_DONE_en_a.txt") -and (Test-Path "$out\_DONE_en_b.txt")
        if ($enDone) {
            if (-not (Test-StreamAlive 'zh_a') -and -not (Test-Path "$out\_DONE_zh_a.txt")) { Start-Stream 'zh_a' $zhATail 'schinese' '0.6' }
            if (-not (Test-StreamAlive 'zh_b') -and -not (Test-Path "$out\_DONE_zh_b.txt")) { Start-Stream 'zh_b' $groupB 'schinese' '1.0' }
            if (-not (Test-StreamAlive 'zh_a2') -and -not (Test-Path "$out\_DONE_zh_a2.txt")) { Start-Stream 'zh_a2' $zhA2 'schinese' '0.8' }
        }
    }
    exit
}

Write-Log 'watchdog up'

while (-not (Test-Path $stop)) {
    if (-not (Test-StreamAlive 'en_a')) {
        if (Test-Path "$out\_DONE_en_a.txt") { }
        else { Start-Stream 'en_a' $groupA 'english' '0.6' }
    }
    if (-not (Test-StreamAlive 'en_b')) {
        if (Test-Path "$out\_DONE_en_b.txt") { }
        else { Start-Stream 'en_b' $groupB 'english' '1.0' }
    }

    $enDone = (Test-Path "$out\_DONE_en_a.txt") -and (Test-Path "$out\_DONE_en_b.txt")
    if ($enDone) {
        if (-not (Test-StreamAlive 'zh_a') -and -not (Test-Path "$out\_DONE_zh_a.txt")) {
            Start-Stream 'zh_a' $zhATail 'schinese' '0.6'
        }
        if (-not (Test-StreamAlive 'zh_b') -and -not (Test-Path "$out\_DONE_zh_b.txt")) {
            Start-Stream 'zh_b' $groupB 'schinese' '1.0'
        }
        if (-not (Test-StreamAlive 'zh_a2') -and -not (Test-Path "$out\_DONE_zh_a2.txt")) {
            Start-Stream 'zh_a2' $zhA2 'schinese' '0.8'
        }
        if ((Test-Path "$out\_DONE_zh_a.txt") -and (Test-Path "$out\_DONE_zh_b.txt") -and (Test-Path "$out\_DONE_zh_a2.txt")) {
            Write-Log 'all four streams complete'
            break
        }
    }

    Start-Sleep -Seconds 300
}

Write-Log 'watchdog exit'