# From topics to attributes: the mapping rule and its full output

This note documents the step between the frozen topic model (Section 4.2, `upstream/steam1_taxonomy/`)
and the attribute labels used in estimation (Section 4.3). The step is a reading decision, not a
clustering one, so it is documented here in full rather than through the code alone.

## What the step takes as input

The frozen BERTopic output assigns 10,251 in-scope sentences to 103 groups: 102 topics plus the outlier group (`-1`, 2,232 sentences, 17.9%). Each topic carries a c-TF-IDF term list, a
representative-document set, and a size. The mapping reads the term list and, where the terms were
ambiguous, the representative documents, and assigns the topic to one of the fourteen attributes in
the codebook (`scripts/codebook_14.tsv`) or leaves it unassigned.

## Why not a keyword dictionary

An automatic dictionary was tried first: attributes were expanded into term lists and each topic was
assigned to the attribute with the highest term overlap. It produced assignments that cannot be
defended on inspection. Substring matching pulled in unrelated uses (`mod` matched `mode`, `model`,
`modern`), and topics whose leading terms were a game title were attached to whichever attribute the
title happened to share vocabulary with. The rule below replaced it.

## The assignment rule

A topic is assigned to attribute `A` when all three conditions hold:

1. **Scope.** The topic's leading terms name something the codebook entry for `A` covers, judged
   against the `scope` column rather than the attribute name. The codebook is written to make this
   check possible: each entry states what counts and what is excluded.
2. **Property, not product.** The terms must describe a property of games in general, not one
   particular game, studio, or release.
3. **Evaluative content.** The topic must carry an evaluation of that property, positive or
   negative. A topic that only names a feature, with no stance attached, is not enough: the labels
   are attribute-polarity pairs, and a topic without stance cannot support either polarity.

Three classes of topic are therefore left unassigned:

- **Game-specific topics.** Terms are a title or a title plus its own lore, e.g. topics dominated by
  *Cyberpunk 2077*, *Hollow Knight*, *No Man's Sky*. These describe one product, not a property.
- **Language artefacts.** Topics formed from stop-word-like tokens in a non-English language, which
  reflect tokenisation rather than content. The Portuguese-function-word topic is the clear case.
- **Meta-discussion.** Topics about reviewing, recommending, refunding, or the store itself, which
  concern the review act rather than the game.

## Result

Of the 102 topics, 84 are assigned to one of the fourteen attributes and
18 are unassigned. Assigned topics carry 9,350 sentences (91.2% of the
sentences inside topics); unassigned topics carry 901 (8.8%), which is 7.2 per
cent of the 12,483 in-scope sentences once the outlier group is included. The distribution is
uneven and this matters for estimation: some attributes are carried by a dozen topics and a
thousand sentences, others by a single topic and a few hundred, which bounds how finely their
phrasing can be separated.

| Attribute | Name | Topics | Sentences |
|---|---|---:|---:|
| A01 | Gameplay mechanics | 12 | 1,064 |
| A02 | Content and exploration | 13 | 1,421 |
| A03 | Narrative and characters | 1 | 300 |
| A04 | Difficulty and progression | 10 | 900 |
| A05 | Visuals and audio | 4 | 236 |
| A06 | Technical defects | 13 | 972 |
| A07 | Interface and onboarding | 5 | 426 |
| A08 | Multiplayer and networking | 1 | 463 |
| A09 | Price and value | 7 | 1,053 |
| A10 | Performance | 7 | 309 |
| A11 | Platform and device | 7 | 512 |
| A12 | Mods and Workshop | 1 | 1,366 |
| A13 | Privacy and accounts | 1 | 33 |
| A14 | Community and moderation | 2 | 295 |
| -- | Unassigned | 18 | 901 |
| | **Total** | **102** | **10,251** |

## Topic-level assignments

Every topic, its size, its leading terms, and its assignment. `unassigned` marks a topic kept out by
one of the three exclusion classes above.

| Topic | Sentences | Assigned to | Leading terms |
|---:|---:|---|---|
| 9 | 203 | A01 Gameplay mechanics | ai , game ai , enemy ai , war , units , victory , enemy , ai doesn |
| 12 | 184 | A01 Gameplay mechanics | repetitive , feel repetitive , god mode , gets repetitive , game repetitive , repetitive game , boring repetitive , repetitive gameplay |
| 13 | 162 | A01 Gameplay mechanics | automation , automation game , automation games , best automation , factory automation , like automation , love automation , logistics |
| 16 | 146 | A01 Gameplay mechanics | traffic , traffic ai , lane , single lane , ai , pathfinding , lanes , tm pe |
| 21 | 117 | A01 Gameplay mechanics | city , city building , city builder , builder , building , build city , zoning , cities |
| 46 | 55 | A01 Gameplay mechanics | combat , combat fun , combat bit , enemies , combat slow , combat simple , fights incredibly , combat incredibly |
| 50 | 53 | A01 Gameplay mechanics | bosses , boss , beat boss , bosses fun , final boss , pantheon , beat , boss fights |
| 57 | 48 | A01 Gameplay mechanics | factorio , automation factorio , factorio game , automation , ceiling , wube , factory building , bought factorio |
| 82 | 28 | A01 Gameplay mechanics | loop , gameplay loop , fight clunky , make run , core loop , gameplay , core , core gameplay |
| 85 | 27 | A01 Gameplay mechanics | factory , sleep , production line , production , sleep quit , factory sleep , factory optimized , improve bottleneck |
| 97 | 21 | A01 Gameplay mechanics | turn based , based , based combat , like turn , turn , based game , tight controls , combat |
| 101 | 20 | A01 Gameplay mechanics | civilization vi , civ ai , civilization , civs , civs ai , ai civ , vi , civ |
| 1 | 721 | A02 Content and exploration | updates , free updates , free , 10 years , update , updates game , years , updates free |
| 15 | 147 | A02 Content and exploration | replayability , th , tr , th th , replayability replayability , tr th , th tr , tr tr |
| 19 | 130 | A02 Content and exploration | ship , corvette , space , planet , planets , ships , exploring , space stations |
| 32 | 76 | A02 Content and exploration | cosmos , cosmos update , new cosmos , recent cosmos , update just , update , update started , update cosmos |
| 38 | 64 | A02 Content and exploration | expedition , expeditions , universe , update expedition , star citizen , space game , space , free updates |
| 41 | 61 | A02 Content and exploration | hades , roguelikes , play hades , replayability hades , game hades , playing hades , hades feels , hades ii |
| 55 | 50 | A02 Content and exploration | roguelike , roguelite , rougelike , rogue , rouge , roguelikes , roguelike games , roguelike game |
| 67 | 36 | A02 Content and exploration | space age , age dlc , age , space , space dlc , age expansion , playtime , dlc space |
| 77 | 31 | A02 Content and exploration | endgame , endgame content , endgame stuff , stuff great , near endgame , epilogue , wait endgame , bond gods |
| 78 | 30 | A02 Content and exploration | replayable , replay value , replay , mods replaying , value game , value , especially mods , replayability mods |
| 83 | 28 | A02 Content and exploration | missing , game missing , missing don , missing missing , missing games , meaningless , family , book family |
| 89 | 26 | A02 Content and exploration | replayability , replayability great , incredible replayability , vanity options , unnecessary sex , ultra addictive , true soul , touch multiplayer |
| 96 | 21 | A02 Content and exploration | achievement , achievements , achievements grind , achievement grind , getting achievements , grinding achievements , achievements steam , boring grind |
| 4 | 300 | A03 Narrative and characters | npc , npcs , dialogue , talk , npc dialogue , yap , interact , quests |
| 6 | 229 | A04 Difficulty and progression | grindy , grind , game grind , like grind , farming , fun grind , bit grindy , want grind |
| 7 | 217 | A04 Difficulty and progression | difficulty , higher difficulty , hard difficulty , difficulty game , higher , normal , difficulty level , normal difficulty |
| 17 | 141 | A04 Difficulty and progression | slow , little slow , slow start , bit slow , game slow , pace , slow pace , slow slow |
| 39 | 62 | A04 Difficulty and progression | average grind , grind level , level average , average , level , grind , depends based , depends difficulty |
| 42 | 60 | A04 Difficulty and progression | grind grind , grind , grindy grind , grind bit , bit grindy , grindy , bit ,  |
| 43 | 59 | A04 Difficulty and progression | grind grind , grind ,  ,  ,  ,  ,  ,  |
| 69 | 35 | A04 Difficulty and progression | difficulty difficulty , difficulty ,  ,  ,  ,  ,  ,  |
| 70 | 34 | A04 Difficulty and progression | grind grind , grind , grind sure , grindy platinum , platinum grind , grind grindy , sure grind , platinum |
| 72 | 32 | A04 Difficulty and progression | grind grind , grind , disposal grind , fetuses , corpo fetuses , garbage disposal , grind corpo , fetuses garbage |
| 73 | 31 | A04 Difficulty and progression | difficulty difficulty , difficulty , issues difficulty , enjoyable difficulty , difficulty enjoyable , balance issues , difficulty balance , enjoyable |
| 27 | 83 | A05 Visuals and audio | balanced , balance , balanced game , unbalanced , fairly balanced , weapons , perfectly balanced , game balanced |
| 29 | 79 | A05 Visuals and audio | voice , voice acting , acting , art , artstyle , design , music , characters |
| 61 | 44 | A05 Visuals and audio | art , chips , expression , wise , playing fun , dash , just feel , unique |
| 79 | 30 | A05 Visuals and audio | edgy , prettier , realistic , graphics beautiful , graphics , texture , style , actively looking |
| 8 | 208 | A06 Technical defects | crashes , crashing , crash , keeps crashing , game crashes , crashed , game crashing , freezes |
| 11 | 197 | A06 Technical defects | kill , bugs , kill bugs , bugs bugs , pollution , bugs funny , killing , lots bugs |
| 14 | 160 | A06 Technical defects | game bugs , bug game , bugs game , bugs , riddled bugs , lot bugs , game bug , bug |
| 31 | 76 | A06 Technical defects | glitches , glitch , glitches game , game glitches , gameplay glitches , glitches fixed , updates glitches , minor glitches |
| 51 | 51 | A06 Technical defects | broken , broken game , game broken , broken broken , broken finally , broken point , broken recommend , just broken |
| 54 | 50 | A06 Technical defects | unplayable , game unplayable , unplayable game , literally unplayable , unplayable unplayable , borderline unplayable , borderline , buying multiple |
| 60 | 44 | A06 Technical defects | game breaking , breaking , breaking bugs , breaking game , fixed , atop mountain , valid concerns , visual artifacts |
| 65 | 41 | A06 Technical defects | save , corrupted , file , save file , reload , black screen , reload save , saves |
| 68 | 35 | A06 Technical defects | bugs bugs , fix bugs , bug inside , defensible released , defensible , bugs automating , bugs cares , bugs faced |
| 75 | 31 | A06 Technical defects | terrarium bugs , terrarium , big terrarium , game big , bugs game , big , aka terrarium , worlds explore |
| 81 | 29 | A06 Technical defects | big terrarium , terrarium , terrarium bugs , game big , bugs game , big , haven slept , bug haven |
| 84 | 28 | A06 Technical defects | buggy buggy , buggy , buggy mess , mess , way buggy , buggy times , add library , ago way |
| 95 | 22 | A06 Technical defects | jank , act , janky , janky buggy , wierd , feel janky , janky disconnected , act just |
| 10 | 197 | A07 Interface and onboarding | tutorial , tutorial just , tutorial tutorial , tutorials , game tutorial , finished tutorial , playing tutorial , skip tutorial |
| 20 | 120 | A07 Interface and onboarding | controls , control , camera , controls controls , responsive , controls just , snappy , getting used |
| 58 | 46 | A07 Interface and onboarding | interface , ui , user interface , user , ui genuinely , interface awful , kind dated , little clunky |
| 62 | 42 | A07 Interface and onboarding | menus , menu , deals , deals menu , menus bit , menu menus , main menu , scroll |
| 98 | 21 | A07 Interface and onboarding | qol , qol features , qol feature , qol things , lot qol , gold standard , life game , understand progression |
| 3 | 463 | A08 Multiplayer and networking | multiplayer , op , solo , friends , coop , play multiplayer , single player , friend |
| 2 | 713 | A09 Price and value | dlc , game dlc , dlc dlc , buy dlc , dlcs , paid dlc , base game , paid |
| 25 | 88 | A09 Price and value | paradox , cs2 , cs1 , paradox game , dlc paradox , games dlc , swedish , swedish company |
| 30 | 76 | A09 Price and value | phantom , liberty , phantom liberty , liberty dlc , dlc phantom , game phantom , time phantom , especially phantom |
| 37 | 65 | A09 Price and value | game expensive , expensive , price , sale , price tag , expensive game , tag , considering performance |
| 44 | 58 | A09 Price and value | dlcs , space age , mods space , age , game dlcs , mods dlcs , dlcs mods , need mods |
| 86 | 27 | A09 Price and value | refund , wish refund , refunded , return , refund wish , vendor , wish return , window |
| 88 | 26 | A09 Price and value | expensive , way expensive , expensive way , available supermarket , 25 bucks , amazing expensive , chilled , chilled vibes |
| 36 | 68 | A10 Performance | fps , 60 fps , 30 fps , 120 , 60 , settings , 120 fps , rtx |
| 40 | 61 | A10 Performance | optimization , optimized , optimization terrible , bad optimization , terrible optimization , optimization optimization , errors optimization , wasn optimized |
| 45 | 57 | A10 Performance | optimization , optimization game , optimized , optimized game , poorly optimized , optimization great , poor optimization , gameplay inadequate |
| 56 | 49 | A10 Performance | laggy , lag , lagging , pc laggy , really laggy , laggy game , lag game , computer |
| 76 | 31 | A10 Performance | grows , city grows , high end , performance drops , population , drops , city , drops significantly |
| 94 | 23 | A10 Performance | performance , performance 10 , performance performance , problem performance , performance entire , performance fairly , single poor , 10 performance |
| 99 | 20 | A10 Performance | laptop , play laptop , super computer , game look , runs super , end pc , holes , gpu |
| 18 | 137 | A11 Platform and device | controller , keyboard , mouse , play controller , keyboard mouse , xbox controller , controller game , better controller |
| 23 | 93 | A11 Platform and device | vr , vr mode , play vr , playing vr , game vr , vr game , vr played , mode |
| 24 | 91 | A11 Platform and device | mac , macos , play mac , great mac , played mac , windows , apple , mac version |
| 33 | 75 | A11 Platform and device | linux , proton , compatibility , linux works , linux support , linux linux , works , great linux |
| 34 | 72 | A11 Platform and device | steam deck , deck , steam , deck perfect , deck game , deck great , great steam , deck steam |
| 93 | 24 | A11 Platform and device | deck , steam deck , great steam , deck runs , runs great , runs , runs steam , oled |
| 100 | 20 | A11 Platform and device | ps4 , pc console , bought ps4 , game ps5 , ps5 , console , played ps4 , pc |
| 0 | 1,366 | A12 Mods and Workshop | mod , mods , modding , modding community , workshop , mods make , community , mod support |
| 71 | 33 | A13 Privacy and accounts | eula , privacy , privacy policy , data , policy , agreement , new eula , policy privacy |
| 5 | 264 | A14 Community and moderation | moderation , atatürk , historical , turkish , discord , mustafa , mustafa kemal , kemal atatürk |
| 74 | 31 | A14 Community and moderation | sprint , didn understand , review like , harrassing , waited 100 , badly bad , applying following , walk toggle |
| 22 | 107 | unassigned | civ , civ vi , vi , civ game , civ games , vii , civ vii , better civ |
| 26 | 85 | unassigned | wish , game wish , wish play , think like , like wish , games wish , time wish , didn think |
| 28 | 79 | unassigned | cyberpunk , cyberpunk 2077 , 2077 , cdpr , play cyberpunk , cyberpunk really , game cyberpunk , release dlc |
| 35 | 70 | unassigned | que , jogo , en , la , el , juego , muito , los |
| 47 | 55 | unassigned | knight , hollow knight , hollow , silksong , metroidvania , knight silksong , play hollow , kingdom |
| 48 | 54 | unassigned | patch , patches , resource patches , projekt red , patches game , oil patch , projekt , 31 |
| 49 | 53 | unassigned | skylines , cities skylines , cities , skyline , city skylines , make cities , city , crime |
| 52 | 51 | unassigned | hello , hello games , team hello , years hello , murray team , games released , games , murray |
| 53 | 51 | unassigned | h3 , h1 , h2 , th h3 , h3 th , th , th th , settings fps |
| 59 | 45 | unassigned | simcity , sim city , sim , city building , simulation , building game , transit , simulation game |
| 63 | 42 | unassigned | terraria , vanilla terraria , terraria best , minecraft content , spoiler , playing terraria , mods terraria , terraria incredible |
| 64 | 41 | unassigned | bugs bugs , anal , anal bugs , bugs anal , bug count , bugs included , classified bugs , classified |
| 66 | 38 | unassigned | sky , man sky , man , mans sky , mans , sky best , years man , years years |
| 80 | 29 | unassigned | fps games , fps , best fps , fps rpgs , rpgs , like fps , fps gamer , play fps |
| 87 | 27 | unassigned | stardew , stardew valley , valley , harvest moon , harvest , moon , game stardew , slots |
| 90 | 25 | unassigned | nms , starfield , nms update , like nms , nms just , couple months , hello , hello games |
| 91 | 25 | unassigned | night city , night , dreams emptied , broken dreams , crushed spirits , transform night , city machine , emptied |
| 92 | 24 | unassigned | review , update review , negative review , ll update , negative , wish steam , wish neutral , positive |

## Reproducing the table

The assignments are held as a literal dictionary in `scripts/figures/make_fig5_topic_map.py`
(`MAP`), keyed by topic id, with `R` marking the unassigned group; the same table is written to
`results/figures/topic_attribute_map.csv`. Because the decision is human, reproducing it means
re-reading the term lists, not re-running a model: change `MAP` and regenerate to test an
alternative reading. The topic model itself does not need to be refitted.

## Two limits worth stating

- The mapping is one-to-one by construction. A topic that discusses two attributes is assigned to
  the dominant one, so a few attributes lose mentions that the sentence-level labels later
  recover. This is why the mapping is used to characterise the corpus and not to produce the
  labels.
- Tenure of the decision: the rule was fixed before the 100,000-review labelling, so no attribute
  estimate depends on a post hoc reading of which topics supported it.
