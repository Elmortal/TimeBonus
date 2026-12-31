# Bed Scene emotes for Emotecraft (Minecraft 26.4.1, Fabric)

A matched pair of looping, NSFW-flagged Emotecraft emotes: both players lie
flat on a bed and bounce in sync — **Bed Scene (Top)** rocks its hips and
throws its head back, **Bed Scene (Bottom)** lies underneath with knees up,
gripping the headboard, thrashing in the opposite phase.

> 18+ joke emote for private servers with consenting players only. Both
> files carry `"nsfw": true`, so they sit behind Emotecraft's NSFW filter.

## Requirements (Minecraft 26.4.1, Fabric)

- Minecraft **26.4.1** (Fabric)
- **Fabric Loader** 0.20.x for 26.4.x
- **Emotecraft 3.6.0** build for 26.4 (`3.6.0-b.build.182 for 26.1-26.4`)
- **PlayerAnimationLibrary** — required by the newest Emotecraft Fabric builds

Get them from the official pages linked on
[Emotecraft's Modrinth/CurseForge listing](https://www.curseforge.com/minecraft/mc-mods/emotecraft/files/all)
and follow the current docs at <https://docs.zigythebird.com/emotecraft/>.

## Install

1. Pick **one flavour per role** (don't install both — you'd get duplicates):

   | Role | Primary (recommended) | PAL / Blockbench flavour |
   |------|-----------------------|--------------------------|
   | Top | `bed-scene-top.json` | `bed-scene-top_pal.json` |
   | Bottom | `bed-scene-bottom.json` | `bed-scene-bottom_pal.json` |

   The primary `.json` files use the classic Emotecraft format (same as the
   built-in emotes) and loop seamlessly — the bounce repeats from tick 12
   forever until you move. The `_pal.json` files are the same choreography
   in Blockbench/GeckoLib format for PlayerAnimationLibrary loaders; they
   loop the whole animation (intro included) and drop the arm-bend channel.

2. Copy the chosen `.json` plus its matching `.png` icon into your instance's
   **`emotes`** folder — the folder next to `mods`
   (`.minecraft/emotes/`, or use “Open emotes folder” in Emotecraft's config).
3. Launch, press **B** to open the emote wheel, and find the pair under
   All Emotes (enable the NSFW category if your filter hides them).

## Playing the scene

- Stand **on the same bed block, facing the same way**, then start
  **Top** on one player and **Bottom** on the other as simultaneously as you
  can — they share identical tick timings, so they stay in sync.
- Walking/sneaking cancels the emote (that's how you get up).
- The lying height is tuned for a vanilla bed mattress. If you float or clip
  on a modded bed, adjust `y` in `TOP_A` / `BOTTOM_A` (see below) and re-run
  the generator.

## Tuning / regenerating

Edit `generate_emotes.py` and re-run `python3 generate_emotes.py`:

- `BOUNCE_HALF_PERIOD = 8` — ticks between thrust poses (8 ≈ 150 bounces/min;
  try 10 for 120/min, 6 for 200/min).
- `TOP_A` / `TOP_B` / `BOTTOM_A` / `BOTTOM_B` — poses in degrees
  (`pitch` = bend forward/back, `yaw` = turn, `roll` = sideways tilt,
  `bend` = arm elbow bend, `y`/`z` = torso offsets in model units, 16 = 1 block).
- **Duration is endless**: every emote is `isLoop: true` with
  `returnTick = 12` and `endTick = 140`, where the pose at tick 140 is
  exactly pose A again — so the A/B bounce repeats seamlessly forever
  until the player moves or cancels the emote. There is no auto-finish
  and no settle pose any more. `LOOP_TICKS` in the generator controls how
  many bounce cycles (8) make up one pass of the loop segment.

To edit visually in Blockbench instead: install the GeckoLib Animation
Utils plugin, open KosmX's player `.bbmodel` template from
<https://github.com/KosmX/emotes/tree/dev/blender>, and rebuild the poses on
the `torso`, `head`, `right_arm`, `left_arm`, `right_leg`, `left_leg` bones.

## Версия для пары: он + она (Couple)

Отдельная пара эмотов именно для парня и девушки — позы заметно различаются,
а тайминг тот же, что у Bed Scene (шаг 8 тиков, луп с тика 12), поэтому
пары можно миксовать: например Couple-парня с Bed Scene-девушкой снизу.

| Роль | Primary (рекомендуется) | PAL flavour | Иконка |
|------|-------------------------|-------------|--------|
| Парень сверху | `couple-boyfriend-top.json` | `couple-boyfriend-top_pal.json` | `couple-boyfriend-top.png` (♂) |
| Девушка снизу | `couple-girlfriend-bottom.json` | `couple-girlfriend-bottom_pal.json` | `couple-girlfriend-bottom.png` (♀) |

- **Парень (сверху):** упирается прямыми руками в кровать по бокам от её
  головы, смотрит на неё вниз, колени согнуты, толкает бёдрами вперёд-вверх.
- **Девушка (снизу):** руки вокруг партнёра, ноги подняты и обнимают его
  (согнуты в коленях), на каждый толчок прогибается и тонет в матрас,
  голова откидывается назад и качается в стороны.

Установка и игра — как выше: одна пара файлов в `.minecraft/emotes/`,
оба встают на один блок кровати в одну сторону и запускают свои эмоты
одновременно. Настройка поз — таблицы `BOY_A/BOY_B` и `GIRL_A/GIRL_B`
в `generate_emotes.py`, затем перегенерация. Длительность у всех эмотов
бесконечная: луп A↔B крутится вечно, пока игрок не двинется/не отменит эмот.

## Готовые зипы по ролям

В папке `../zips/` лежат два архива (собираются генератором автоматически):

- **`emotes-for-her.zip`** — только женские роли: **30 эмотов**
  (`bed-scene-bottom`, `couple-girlfriend-bottom`, все `pos-*-her`) —
  по `.json` + `.png` + `INSTALL.txt` (61 запись).
- **`emotes-for-him.zip`** — только мужские роли: **30 эмотов**
  (`bed-scene-top`, `couple-boyfriend-top`, все `pos-*-him`) —
  по `.json` + `.png` + `INSTALL.txt` (61 запись).

Распаковать всё в `.minecraft/emotes/` — и готово. В зипах только primary
(legacy) flavour; PAL-варианты лежат рядом в этой папке, если нужны именно они.

## Библиотека поз (28 поз × 2 роли, всего 60 эмотов с Bed Scene и Couple)

Каждая поза — пара эмотов «она» (♀) + «он» (♂), файлы `pos-<поза>-her.*` и
`pos-<поза>-him.*` (+ PAL-варианты `*_pal.json`). Все на том же тайминге
(луп с тика 12, шаг 8 тиков), поэтому роли разных поз тоже остаются в
синхроне, если вдруг захочется смиксовать. Куда вставать:

| Поза | Она (`-her`) | Он (`-him`) | Как встать в игре |
|------|--------------|-------------|-------------------|
| Собачка | на четвереньках, прогиб с толчком | на коленях сзади, толкает вперёд | оба в одну сторону, он вплотную сзади неё на кровати |
| Наездница | сидит верхом лицом к нему, прыгает | лёжа на спине, руки на её бёдрах | он на спине, она сверху развёрнута лицом к его голове |
| Обратная наездница | сидит верхом спиной к нему, откинулась назад | лёжа на спине, смотрит вдоль её спины | он на спине, она сверху лицом к его ногам |
| Ложки на боку | спереди на боку, вдавливается назад | сзади на боку, обнимает за талию | оба на боку в одну сторону, он вплотную сзади |
| Лотос | на его коленях лицом к нему, руки за шеей | сидя со скрещенными ногами, держит её | сидя лицом друг к другу на одном блоке |
| Стоя у кровати | наклонена, опирается руками на кровать | стоит сзади, наклонившись, руки на талии | она у края кровати наклоняется на неё, он вплотную сзади стоя |
| Ноги вверх | на спине, ноги подняты вверх, держится за изголовье | сверху в упоре на руках между её ног | оба на кровати как в обычной миссионерской, её ноги подняты |
| Сбоку лицом к лицу | на боку, обнимает его, ноги переплетены | на боку лицом к ней (зеркальный вал), обнимает в ответ | лёжа рядом на боку лицом друг к другу |
| На коленях в одну сторону | сидит у него на коленях спиной к его груди, болтает ногами | сидит на краю кровати, ноги свешены, держит её за талию | он на краю кровати свесив ноги, она у него на коленях, оба в одну сторону |
| На краю кровати | на спине на краю, таз у края, голени свешены, ноги разведены | стоит у края лицом к ней, наклонившись | она на краю кровати, он стоит перед кроватью у края лицом к ней |
| Лягушка лёжа | лёжа на животе, ноги разведены «лягушкой» | на коленях сзади, нагнувшись над ней | на кровати, она на животе спереди, он сзади на коленях |
| У стены стоя | стоит лицом к нему, одна нога поднята вокруг его пояса, руки за шеей | стоит лицом к ней, поддерживает её ногу и талию | у стены/кровати вплотную лицом друг к другу |
| Глубоко, ноги к груди | на спине, колени прижаты к груди, держится за изголовье | сверху в упоре, толкает вниз-вперёд | миссионерская; её ноги сильно согнуты к груди |
| Ножницы | на спине, одна нога поднята вбок, вторая низкая вбок | сверху между ног, широкая стойка | миссионерская; её ноги «ножницами» в стороны |
| Собачка стоя | стоит наклонённая, руки на своих коленях | стоит сзади, руки на её бёдрах | стоя у кровати/стены, она наклонена, руки на коленях |
| Наездница наклонённая | верхом, наклонена далеко вперёд грудью к нему | лёжа на спине под ней, руки на её бёдрах | как наездница, но она наклоняется вперёд |
| Обратная с опорой назад | верхом спиной к нему, отклонилась назад на руки | лёжа на спине, смотрит вдоль её спины, руки на её бёдрах | обратная наездница с опорой руками сзади на кровать |
| Ложки наоборот | сзади на боку, обнимает его рукой за талию | спереди на боку, вдавливается назад в неё | ложки наоборот: он спереди, она сзади вплотную |
| Полусидя у изголовья | на его коленях лицом к нему, прижимается к груди | полусидя спиной к изголовью, ноги вытянуты, опирается на руки | он у изголовья полусидя, она на нём лицом к нему |
| На краю, он на коленях | сидит на краю лицом наружу, руки сзади на кровати, ноги вокруг него | на коленях на полу перед кроватью лицом к ней | она на краю кровати, он на коленях на полу у кровати |
| Мостик | «мостик» на спине: таз высоко, руки у головы, ноги согнуты | на коленях у её таза спереди | она мостиком на кровати, он на коленях перед ней |
| На руках стоя | поднята на руки, ноги высоко вокруг его пояса, руки за шеей | стоит, держит её за бёдра/ягодицы, приседает с ней | стоя лицом друг к другу; он поднял её (ноги вокруг пояса) |
| Одна нога вверх | стоит лицом к нему, одна нога поднята почти вертикально | стоит лицом к ней, поддерживает поднятую ногу и талию | стоя вплотную лицом друг к другу, её нога у него на плече/в руках |
| Ножницы сбоку | на боку лицом к нему, ноги прямые скрещены | на боку лицом к ней (зеркальный вал), ноги скрещены | как «сбоку лицом к лицу», но ноги прямые ножницами |
| Стоя над сидящим | стоит перед ним наклонённая над его коленями | сидит на краю кровати, ноги свешены, руки на её талии | он сидит на краю, она стоит перед ним наклонённая |
| Ноги на плечах | на спине, голени согнуты за его плечами | сверху в упоре, её голени у него за плечами | миссионерская; её ноги согнуты за его плечами |
| Оба на коленях, она спереди | на коленях спиной к нему, руки назад за его шеей, прыгает вниз | на коленях сзади, руки на её бёдрах | оба на коленях в одну сторону, она спереди |
| Лёжа на животе друг на друге | лёжа на животе пластом, ноги разведены | лёжа на животе сверху на её спине, качается | оба на животе в одну сторону, он сверху на её спине |

Иконки различаются цветом одеяла по позе + ♂/♀ по роли. Позы сидения и
коленей рассчитаны на кровать/мягкую поверхность; если на обычной кровати
тело чуть висит или тонет — подправь `y`/`z` в таблицах поз
(префиксы всех поз — `DOGGY_*`, `COWGIRL_*`, …, `PRONEBONE_*`
в `generate_emotes.py`) и перегенерируй — зипы в `../zips/` пересоберутся сами.

## Совместимость пар («ровно»)

Все 60 эмотов живут на **одной сетке**: поза A на тике 12, поза B на тике 20,
шаг 8 тиков, луп 12→140, стоп 152 — поэтому любая пара «она+он» запускается
вместе и не рассинхронизируется, а роли можно миксовать между позами.
Высоты тел выровнены по общим якорям (лежа снизу `y=-3.8`, верхний партнёр
`y≈+1.2` — ровно на толщину корпуса выше, колени `y=-1.6`, сидя `y≈-5`,
стоя `y=0`), при соблюдении позиций из таблицы выше тела встают ровно.

После любой правки поз прогоняй аудит — он проверит комплектность пар,
одинаковость тайминга, бесшовность лупа, якоря pitch/y по каждой паре,
зазоры стопка/сидя-на-лежащем и содержимое зипов:

```bash
python3 check_compat.py   # в этой папке; exit 0 = всё совместимо
```
