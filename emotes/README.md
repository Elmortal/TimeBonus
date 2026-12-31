# Bed Scene emotes for Emotecraft (Minecraft 26.4.1, Fabric)

A matched pair of looping, NSFW-flagged Emotecraft emotes: both players lie
flat on a bed and bounce in sync — **Bed Scene (Top)** rocks its hips and
throws its head back, **Bed Scene (Bottom)** lies underneath with knees up,
gripping the headboard, thrashing in the opposite phase.

> 18+ joke emote for private servers with consenting players only. Both
> files carry `"nsfw": true`, so they sit behind Emotecraft's NSFW filter.

## Быстрый старт (RU): куда класть файлы и что за что отвечает

### Куда класть — две разные папки, не путать!

```
.minecraft/                       <- папка твоей установки Minecraft (Fabric)
├── mods/                         <- СЮДА только .jar МОДОВ (их качаешь сам, в этом репозитории их нет):
│   ├── fabric-loader-...jar            (загрузчик Fabric под 26.4.1)
│   ├── emotecraft-...-fabric-...jar    (Emotecraft 3.6.0 для 26.4)
│   └── PlayerAnimationLibrary-...jar   (обязателен для новых сборок Emotecraft)
│
└── emotes/                       <- СЮДА наши эмоты: .json + .png ПАРАМИ с одинаковым именем:
    ├── pos-doggy-her.json              (сама анимация)
    ├── pos-doggy-her.png               (иконка в колесе эмоций)
    └── ... остальные позы своей роли ...
```

Правила:

- **`.jar` моды — только в `mods/`**, наши `.json`/`.png` — **только в `emotes/`**.
  JSON в `mods/` игра не увидит, а `.jar` в `emotes/` — тем более.
- Имя `.png` должно **точно совпадать** с именем `.json`
  (`pos-doggy-her.json` ↔ `pos-doggy-her.png`), иначе не будет иконки
  (сам эмот при этом работать будет).
- На роль — **один** вариант: либо обычный `.json`, либо `*_pal.json`
  (PAL-версия). Оба сразу = дубли в колесе. PAL нужен только если твой
  загрузчик эмотов — PlayerAnimationLibrary-формат; в обычных случаях
  бери обычные `.json` (они же лежат в зипах `../zips/`).
- `.py`, `.zip` и этот README в игру копировать **не надо** — это исходники
  и упаковка. Зип просто распаковываешь в `emotes/`.
- В игре: клавиша **B** открывает колесо; наши позы — в All Emotes,
  при включённом фильтре их прячет пометка NSFW (включи категорию NSFW в конфиге).

### Что за что отвечает (файлы репозитория)

| Файл | За что отвечает |
|------|-----------------|
| `pos-*.json`, `bed-scene-*.json`, `couple-*.json` | **Сама анимация** — все позы и движения. Это главный файл, его и кладёшь в `emotes/`. |
| `pos-*_pal.json` | Та же анимация в формате Blockbench/GeckoLib для PAL-загрузчиков (альтернатива, не вместе с обычным). |
| `*.png` (256×256) | Иконка позы в колесе эмоций (кровать + сердечко; цвет одеяла = поза, ♂/♀ = роль). |
| `../zips/emotes-for-her.zip` | Готовый пак **для девушки**: все её 30 эмотов (`.json`+`.png`) + `INSTALL.txt`. Распаковать в `emotes/`. |
| `../zips/emotes-for-him.zip` | Готовый пак **для парня**: все его 30 эмотов + `INSTALL.txt`. Распаковать в `emotes/`. |
| `generate_emotes.py` | **Генератор**: все позы описаны таблицами в коде (`TOP_A`, `DOGGY_HER_A`, …). Правишь тут → перегенерируешь всё (JSON, PNG, зипы). |
| `check_compat.py` | **Аудит совместимости**: проверяет, что все 60 эмотов синхронны, лупы бесшовные, высоты выровнены, а зипы целые. Запуск: `python3 check_compat.py`. |
| `README.md` (этот файл) | Документация: установка, таблица поз и куда вставать под каждую. |

### Что внутри `.json` (главные поля)

```json
{
  "name": "Поза: Собачка (она)",     <- название в колесе (клавиша B)
  "author": "Elmortal",
  "description": "...",
  "uuid": "...",                      <- уникальный id эмота (не менять руками)
  "emote": {
    "beginTick": 12, "endTick": 140, "stopTick": 152,   <- тайминги (20 тиков = 1 сек)
    "isLoop": true, "returnTick": 12,                   <- бесконечный луп 12 -> 140
    "degrees": true, "nsfw": true,
    "moves": [                                          <- кадры анимации:
      { "tick": 0,  "easing": "inOutSine", "torso": {...} },
      { "tick": 12, ...поза A... }, { "tick": 20, ...поза B... }, ...
    ]
  }
}
```

В кадре (`moves`) каждая кость — `torso` (корпус), `head` (голова),
`rightArm`/`leftArm` (руки), `rightLeg`/`leftLeg` (ноги) — крутится тремя
углами и сдвигается:

| Поле | Что делает |
|------|------------|
| `pitch` | наклон вперёд/назад (главный ход во всех позах) |
| `yaw` | поворот влево/вправо |
| `roll` | наклон вбок (ноги в стороны, вал на боку, голова вбок) |
| `bend` | сгиб: колено у ноги, локоть у руки |
| `x`/`y`/`z` | сдвиг кости (у корпуса: `y` — выше/ниже, `z` — вперёд/назад толчок) |
| `tick` | момент кадра (20 тиков = 1 секунда; у нас A=12, B=20, A=28…) |
| `easing` | плавность перехода к следующему кадру (`inOutSine` и т.п.) |

Пара для игры: файл `...-her` у девушки + парный `...-him` у парня с тем же
префиксом позы (`pos-doggy-her` ↔ `pos-doggy-him`), встать по таблице поз
ниже и запустить одновременно.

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
- **Pose tables use FILE sign conventions** (v3, FK-verified against the
  built-in emotes): torso `pitch > 0` bends forward (−90 = lying on back);
  limb `pitch < 0` swings forward; `bend` folds knees back (+) and elbows
  forward (−); `roll` spreads right limbs with negative values.
  Torso `y`/`z` are the desired **HIP offset** from the rest hip point
  (hip renders at `(0, 12+y, z)`; bed top / floor = model `y = 0`, so a
  player standing beside a bed has the bed top at `y = +9`).
  `fix_pose()` places the torso pivot so the rendered hip lands exactly
  there, attaches leg pivots to the hip point and shoulders/head to the
  torso transform; limbs with a **`plant`** target are IK-solved so feet
  and hands stay glued to the bed/floor while the hips thrust.
  `check_compat.py` FK-verifies all of this from the generated files.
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
