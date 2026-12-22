# Chain the Chinese stream onto the English run: wait until no English collector
# is alive, then start the same 22 games in Simplified Chinese, split in two.
# Safe to run twice; each invoked collector resumes from its own meta cursor.

$ErrorActionPreference = 'Continue'
$code = 'D:\BaiduSyncdisk\pythonwork\paper2026\Steam_Attribute_Kano_Code\steam_collect_cells_v03.py'
$root = 'D:\BaiduSyncdisk\成都理工大学重要文件夹\2026年论文\Steam_Research\Paper_B_Attribute_Kano'
$out = "$root\data\raw_full_2023Q3_2026Q4"

$groupA = '2358720:BlackMythWukong,4115450:PhantomBladeZero,1086940:BaldursGate3,1245620:EldenRing,1174180:RDR2,553850:Helldivers2,1623730:Palworld,105600:Terraria,413150:StardewValley,367520:HollowKnight,1091500:Cyberpunk2077'
$groupB = '292030:Witcher3,1771300:KCD2,814380:Sekiro,990080:HogwartsLegacy,275850:NoMansSky,289070:Civ6,1145360:Hades,255710:CitiesSkylines,427520:Factorio,108600:Zomboid,294100:RimWorld'

function Get-EnglishCollectors {
    Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
        Where-Object { $_.CommandLine -like '*steam_collect_cells_v03.py*' -and
                       $_.CommandLine -like '*--language english*' }
}

"$(Get-Date -Format 'HH:mm:ss') watcher started; waiting for English streams" |
    Out-File -Append -Encoding utf8 "$root\logs\chain_zh.log"

while ((Get-EnglishCollectors).Count -gt 0) {
    Start-Sleep -Seconds 300
}

"$(Get-Date -Format 'HH:mm:ss') English done; starting Chinese" |
    Out-File -Append -Encoding utf8 "$root\logs\chain_zh.log"

Start-Process -FilePath 'python' -ArgumentList @(
    $code, '--out-root', $out, '--appids', $groupA, '--language', 'schinese',
    '--start-quarter', '2023Q3', '--end-quarter', '2026Q4', '--cap', '0',
    '--delay', '0.5', '--doh'
) -RedirectStandardOutput "$root\logs\full_zh_a.log" -RedirectStandardError "$root\logs\full_zh_a.err" -WindowStyle Hidden

Start-Process -FilePath 'python' -ArgumentList @(
    $code, '--out-root', $out, '--appids', $groupB, '--language', 'schinese',
    '--start-quarter', '2023Q3', '--end-quarter', '2026Q4', '--cap', '0',
    '--delay', '0.8', '--doh'
) -RedirectStandardOutput "$root\logs\full_zh_b.log" -RedirectStandardError "$root\logs\full_zh_b.err" -WindowStyle Hidden

"$(Get-Date -Format 'HH:mm:ss') Chinese streams launched" |
    Out-File -Append -Encoding utf8 "$root\logs\chain_zh.log"