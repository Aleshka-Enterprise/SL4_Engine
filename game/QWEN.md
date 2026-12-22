# SL4 Engine — шпаргалка для агента

Игровой движок на Python 3.10+ / pygame-ce. Демо-сцена — Flappy Bird.
Корень git-репозитория: `C:\projects\SL4_Engine` (рядом лежат `game-editor/` и `level_docs.json`, не рассматривались).

Запуск: судя по импортам `game.*` и пути дамп-файла `game/game_profile.prof` — из `C:\projects\SL4_Engine`: `python -m game.main`.
Инструменты: ruff + black (line-length 100, двойные кавычки), pyright. Тестов пока нет.

## Как стартует игра (main.py)

1. `pygame.init()` + `pygame.mixer.init(44100, -16, 2, buffer=512)`
2. `SystemManager.init()` → `RenderSystem.init_window()` (1500×800, RESIZABLE, vsync)
3. `FlappyBird()` — создаёт только стартовый экран; **`run()` не вызывается**. Игра стартует по JUMP → `restart_scene()` → `run()`
4. Цикл: `dt = clock.tick(FPS=144)/1000`, кламп `min(dt, 0.05)` → `SystemManager.update(dt)`
5. При `DEBUG` — cProfile, дамп в `game/game_profile.prof`

## Архитектура: миксины (компоненты) + системы

### База (`core/components/base/`)
- `BaseMixin` — база всех объектов: `_id` (uuid4), `x/y/width/height` с сеттерами → dirty-флаг, `rect` пересобирается лениво; `auto_register`.
- `BaseSystem` — системы на classmethod: `objects = ObservableList(on_change_objects_list)`, `register/destroy/update/destroy_all`.

### Компоненты-миксины (`core/components/`)
- `render/render_mixin.py` **RenderMixin** — `color`, `z_index`, `padding` (4 стороны), `flip_x/y`, `rotation`, `display`, `position="world"|"window"`, `destroy_on_render_exit`. `prepare_to_render(camera)` → `list[RenderCommand]`; при `rotation != 0` RECT-фигура (без спрайтов) отдаётся как IMAGE-команда — повёрнутая цветная surface вокруг центра (pygame.draw.rect поворотов не умеет). Регистрируется в RenderSystem.
- `render/animation/animation_mixin.py` **AnimationMixin** — состояния из папок `<класс>/sprites/<state>/`; класс-кэш кадров `_loaded_frames`, поинстансный `_scaled_cache` (ключ: state/frame/размер/flip/rotation). Режимы: loop/once/random/freeze.
- `render/text/text_mixin.py` **TextMixin** — кэш шрифтов. `render/particle/` — частицы.
- `physics/collision/collision_mixin.py` **CollisionMixin** — `used_collision` (выключенное тело — ghost-фильтр categories=0/mask=0), `collision_response` → тип тела: PUSH→dynamic, STATIC→static (с MoveMixin — kinematic), IGNORE→sensor (с MoveMixin и без гравитации — kinematic-сенсор, пули не падают), `collision_ignore_list`. События: `on_touched` (begin — первое касание), `on_collision` (post_solve — каждый шаг контакта; pymunk шлёт только динамическим-твёрдым парам). `on_landed` платформы → `on_touched`.
- `physics/gravity/gravity_mixin.py` **GravityMixin** — `vel_y` (↔ `body.velocity.y`), `gravity = GRAVITY(1800) × gravity_scale`, `is_on_ground`, `on_land`. Гравитацию начисляет PymunkSystem (дельта перед шагом), `is_on_ground`/`on_land` заполняет детект земли.
- `physics/jump/`, `physics/move/` — JumpMixin, MoveMixin (хук `can_move`).
- `gameplay/health/` HealthMixin (`is_dead`, `destroy_after_dead`; died() срабатывает однократно), `gameplay/interactive/` InteractiveMixin.
- `gameplay/corpse/` **CorpseMixin** (в базе Entity) — режим трупа: при смерти с `destroy_after_dead=False` объект не удаляется, а становится физическим трупом: `unlock_rotation()` (PymunkBodyMixin) снимает moment=inf; `enable_corpse_mode` даёт гарантирующий кувырок (импульс в точку выше центра масс + минимум |angular_velocity| — стоящий box на земле устойчив, трение гасит одно только вращение за ~0.2с); `body.angle` → `obj.rotation` в update_before_render (знак инвертирован: у движка Y вниз); `apply_hit_impulse(direction, damage)` — отбрасывание пулями, power ограничен 300–500 (линейная зависимость от damage выстреливала труп на экраны); `corpse_lifetime` (сек) — автоудаление, None — навсегда. **Переопределён `rect`**: для повёрнутого тела — истинный world-AABB шейпа (иначе остальные объекты толкаются «невидимой стоячей коробкой»). Zombie по умолчанию `destroy_after_dead=False`. Момент/velocity внутри SPACE.step менять безопасно — pymunk запрещает только смену body_type. Смерть не ре-армит ИИ: Enemy.target_is_detected-сеттер гасит value=False у мёртвого (отложенный 0.1с таймер обнаружения из take_damage иначе пересоздавал луп атаки — «труп стреляет»), Entity.on_died обнуляет self.weapon после weapon.destroy().
- `gameplay/event/event_mixin.py` **EventMixin** — `event_listener: list[Event]` → регистрируется в EventsSystem. `Event(keys, KEY_PRESSED|KEY_DOWN|KEY_UP, callback, is_freezable)`.
- `audio/audio_mixin.py` **AudioMixin** — `AudioManager` (синглтон, кэш `Sound`), `SoundGroup` = папка звуков на действие (`<класс>/audio/<group>/`), режимы RANDOM/SEQUENTIAL/LOOP/SINGLE, вариации громкости, защита от наложения по группам. Вызов: `play_sound("группа", ...)`.
- `utils/timer/timer_mixin.py` **TimerMixin** — `add_timer(callback, seconds, loop, call_immediately, persistent)` → TimerSystem. `Timer.update` не исполняет callback удалённого таймера (guard по `is_active`) — удалённый луп-таймер не «достреливает» ещё раз.

### Иерархия объектов (`models/`)
- `entities/entity.py` **Entity** = Corpse + Animation + Health + Audio + Collision + Gravity; `weapon`, `fraction`, `z_index=4`, `collision_response=PUSH`; `on_died` → destroy weapon + (destroy | enable_corpse_mode по `destroy_after_dead`).
- Наследники: `Plane` (прыжок, `gravity_scale=0.2`, смерть при касании), `Player` (выставляет `storage.player`), `Zombie`/враги. Окружение: `Enviroment` → `Building` (движение + коллизия, `is_passed`), `Ground`. Оружие (`Weapon`, база Shotgun/PoisonGun): `kwargs.setdefault("mass", 0.5)` — легче игрока/трупа (масса 1.0), игрок проталкивает лежащее оружие быстрее; своя масса переопределяется kwargs/level JSON.
- Системные объекты: `camera.py` Camera, `background/` BackgroundLayer; UI: `text/counter/`, `ui/status_bar.py`.

### Системы (`core/components/`)
- `system_manager.py` **SystemManager** — порядок: Events → Pymunk → Timer → Render. При паузе (`EventsSystem.is_frozen`) исполняются только `is_freezable=False` (Events, Render).
- `gameplay/event/events_system.py` **EventsSystem** — KEYDOWN/KEYUP через `pygame.event.get`, KEY_PRESSED через `key.get_pressed`; QUIT → `GAME_STATE.IS_RUNNING=False`; `toggle_freeze` — пауза.
- `physics/pymunk/pymunk_system.py` **PymunkSystem** — единственная физическая система движка (старая AABB `physic_system.py` удалена 2026-12-21): владеет `pymunk.Space`, видимые объекты = пересечение зарегистрированных со `storage.render_objects_list` (каллинг по камере), диспетчеризация событий коллизий, детект земли + snap на кромку. Подробности в секции «pymunk» ниже.
- `render/render_system.py` **RenderSystem** — окно; кэш сортировки по z_index (`_sorted_cache`/`_cache_valid`); `update_render_objects` — каллинг по `camera.render_zone`, `on_exit_render_zone`, `destroy_on_render_exit`; `render` — fill неба `(25,150,250)` → blit RenderCommand (RECT/CIRCLE/IMAGE/TEXT) → flip. `is_freezable=False`.
- `utils/timer/timer_system.py` TimerSystem.

### Состояние (`core/storage.py`)
`storage` (GameStorage): `player`, `camera`, `grounds`, `items`, `render_objects_list`, `collision_object_list`, `clock`. `GAME_STATE` (IS_RUNNING/IS_PAUSED), `LEVEL_STATE` (пустышка).

### Камера (`models/system_objects/camera.py`)
`target`, deadzone (1/4…3/4 экрана), look-ahead по направлению движения, экспоненциальное сглаживание (`smooth_time`/`look_ahead_time`), `render_zone` = viewport + padding(1000). Когда viewport выходит из render_zone → `RenderSystem.update_render_objects()` → `PymunkSystem.update_visible_objects()`. Клампы по `MAX_LEVEL` 100000×100000.

### Сцены и уровни
- `scenes/flappy_bird.py` **FlappyBird** (Timer+Audio+Event миксины): стартовый экран (`BackgroundLayer state="startscreen"`) → JUMP → `run()`: Plane, Ground, Counter (счёт), фон, таймер `generate_buildings` каждые 1.5с (2 трубы: padding, `flip_y`, `destroy_on_render_exit`). Смерть (`on_touched`) → `on_plane_dead`: стоп движения Building, через 3с экран game over, JUMP → `restart_scene` = `SystemManager.destroy_all()` + `run()`.
- `core/saveload/saveload.py` — JSON-уровни (`levels/test_level.json`): `CLASS_REGISTRY` (имя класса → класс), `serialize_obj` (`__class__`/`__id__`/`__ref__` через `id()`), `create_objects_from_json`. `load_level` в main закомментирован.
- `settings.py` — DISPLAY 1500×800, KEYS, DEBUG, FPS=144, WINDOW_CAPTION.

---

## pymunk — полная миграция физики (завершена 2026-12-21)

pymunk 7.4.0 установлен в оба venv (корневой `.venv` и `game/venv`, есть cp314-колёса под Python 3.14), добавлен в `requirements.txt`. Вся физика движка — на pymunk: старая AABB-система `PhysicSystem` (`physic_system.py`) удалена; публичный API и пути импортов миксинов не менялись — переписаны только внутренности, игровые сущности и рендер/камера не затрагивались.

### Файлы
- `core/components/physics/pymunk/pymunk_system.py` — **PymunkSystem**: единственная физическая система. Владеет `pymunk.Space`; **space.gravity=(0,0)** — в pymunk 7.4 нет пообъектного `gravity_scale`, поэтому перед каждым шагом каждому динамическому телу добавляется дельта `GRAVITY × gravity_scale × STEP` (объекты без GravityMixin — scale 1.0; полунеявный Эйлер — та же схема интегрирования, что у старой PhysicSystem). Фиксированный шаг `STEP=1/60` с аккумулятором (максимум `MAX_STEPS_PER_FRAME=5` шагов за кадр, излишек отбрасывается). На паузе (freeze) останавливается как обычная freezable-система.
- Детект земли (`_find_ground`/`_update_grounding`): сегментный запрос на 4px вниз от низа тела (сенсоры и себя исключает) → `is_on_ground`; при переходе — `vel_y=0`, `on_land(platform)`, `platform.on_landed(item)` (однократно на переход). **Snap** (`_snap_to_platform`): тело, проникшее в платформу, поднимается на точную верхнюю кромку — дельта-гравитация оставляет солверу равновесное проникновение ~5px (slop + зашаговый снос/bias), snap повторяет MTV-резолв старой PhysicSystem, рендер всегда видит объект ровно на грани. Низ/верх тела для запроса и snap считает `_rotated_half_height` (world-AABB с учётом поворота: `hw*|sin|+hh*|cos|`) — неповёрнутый `item.height/2` для лежащего трупа ошибался на ~25px и раскачивал его телепортами («качели»).
- **Мгновенный MTV-выталкив** (`_resolve_penetrations`, вызывается в конце `update` после `_sync_from_body`): MoveMixin телепортирует объекты внутрь чужой геометрии, а солвер выталкивает только постепенно (bias ~10%/шаг) — игрок «проваливался» в блоки на десятки пикселей. Выталкиваются только PUSH-объекты с включённой коллизией (по оси минимального проникновения); STATIC/кинематика (Ground, Building) и IGNORE (пули, Plane) не двигаются. **Система масс (2026-12-22)**: выталкив дельта-образный и делится между парой обратно массам (`_push_ratio` = M_other/(M_item+M_other), доля статика/кинематики = 1.0 как раньше; вторая доля уходит второму телу через `_push_other`, только динамическим) — игрок (масса 1) толкает тяжёлый труп медленно, лёгкую ракетницу (масса 0.5) быстро. Пересечение считается во float по `_float_bounds` (body.position ± полуразмеры world-AABB с учётом поворота): pygame.Rect урезает координаты до int, и дельта-коррекция по урезанному rect оставляла субпиксельный остаточный врез — фиксированная точка упора терялась, объект «дрожал» с периодом ~4 кадра, камера трясётся. **Блок против статики** (`_new_static_block`): доля «второго» тела гасится, если сдвиг УВЕЛИЧИВАЕТ глубину проникновения в STATIC-геометрию (скольжение вдоль статики легально — в т.ч. для объекта, слегка лежащего в полу без snap; врезаться глубже в стену нельзя — тогда полное выталкивание берёт на себя первое тело). Без блока солверово транзитное проникновение в стену (сотые доли px между шагами) становилось «отмазкой» для долевого сдвига ещё глубже — раскачка «труп-стена-труп». Вращающиеся тела больше не пропускаются: их границы — истинный world-AABB, а дельта-выталкивание вместо полного телепорта не раскачивает лежащий труп (проверено A/B: игрок-стена flips=0 spread=0.000, сэндвичи player-труп/зомби-стена flips=0 pen_wall=0, тяжёлый m=10 28px/2с против лёгкого m=0.3 238px/2с).
- События коллизий: единственный глобальный `SPACE.on_collision(None, None, begin=, post_solve=)` + диспетчеризация через карту `_body_to_obj` и `collision_ignore_list`; begin → `on_touched`, post_solve → `on_collision`. Уничтожение внутри колбэков разрешено: удаление из space откладывается (`_pending_remove`, сливается после `SPACE.step`).
- `core/components/physics/pymunk/pymunk_mixin.py` — **PymunkBodyMixin(BaseMixin)**: тело + форма (`shape="circle"|"box"`, `lock_rotation=True` → moment=inf), `x/y` — левый верхний угол ограничивающего прямоугольника, источник истины — центр `pymunk.Body`. Сеттеры `x/y` телепортируют тело (`_move_body_to_top_left` + `reindex_shapes_for_body`); после каждого шага `_sync_from_body()` копирует тело в `_x/_y` (флаг `_syncing` не даёт сеттерам тянуть тело обратно). Хук `on_size_changed()` — пересборка формы (Player.sit). API: `set_position`, `set_velocity`, `velocity`, `body`, `shape`, `set_collision_enabled`. **Масса**: `mass`-параметр конструктора (дефолт 1.0, передаётся через kwargs/level JSON) и свойство `mass` с сеттером (живая смена `body.mass`/`moment` у динамического тела). Влияет на отдачу от пуль (импульс/mass), ответы солвера и долю выталкивания в MTV (`_push_ratio`); на свободное падение не влияет.
- `models/entities/physics_demo.py` — **PhysicsBall** (PymunkBodyMixin + RenderMixin, рисуется кругом через `RenderType.CIRCLE`; `x/y` в конструкторе — центр мяча) и

### API pymunk 7.4 (проверено headless-пробами — НЕ как в туториалах по 6.x)
- `space.add_collision_handler` НЕ существует. Новый API: `space.on_collision(type_a, type_b, begin=, pre_solve=, post_solve=, separate=, data=)`.
- Колбэки всегда получают 3 аргумента `(arbiter, space, data)` — даже без data передаётся `None`.
- Повторная регистрация той же пары типов ПЕРЕЗАПИСЫВАЕТ предыдущий обработчик → в PymunkSystem один глобальный `on_collision(None, None, begin=, post_solve=)` и диспетчеризация через карту `_body_to_obj`.
- **post_solve срабатывает только для пар динамическое-твёрдое**; сенсорам и кинематическим/статичным телам приходит лишь begin (касание пули-сенсора ловится в `on_touched`).
- `Arbiter.shapes` — список шейпов, у каждого `.body`; `Body` работает как ключ dict. `SegmentQueryInfo` tuple-подобна (`hit[0]` — shape).
- У `Body` НЕТ `gravity_scale` (присваивание молча игнорируется) → гравитация эмулируется дельтой перед шагом.
- Константы типов: `DYNAMIC=0, KINEMATIC=1, STATIC=2` (не порядок C из chipmunk).
- `space.add(shape)` работает, когда тело уже в space; `space.add(body, shape)` для добавленного тела → `AssertionError: Body already added to this space`.
- `Circle.radius` без сеттера → `unsafe_set_radius(r)` + `space.reindex_shape(shape)`.
- `shape.position` — мёртвый атрибут (TypingAttrMixing), позиция только через `body.position`.
- После телепорта тела обязателен `space.reindex_shapes_for_body(body)` — иначе запросы (`segment_query`, broadphase) видят старую позицию.
- Смена `body_type` на DYNAMIC пересчитывает массу/момент из форм (у них масса 0 → nan) → `body.mass`/`body.moment` восстанавливаются вручную (CollisionMixin).
- `segment_query(start, end, radius, shape_filter)` требует явный фильтр, включает сенсоры.
- `ShapeFilter(categories=0, mask=0)` — «призрак»: нет событий коллизий, тело исключено из запросов (так работает `used_collision=False`).
- Сон по умолчанию выключен (`sleep_time_threshold=inf`); `Space` отдаёт `iterations` (10) и `collision_slop` (0.1).

### Ограничения и заметки
- Destroy внутри `on_touched`/`on_collision` разрешён — PymunkSystem откладывает удаление из space до конца шага (`_pending_remove`).
- Смена `body_type` и формы — только вне шага физики (колбэки коллизий исполняются внутри `SPACE.step`).
- `obj.x = ...` / `obj.y = ...` телепортирует тело (сеттер + reindex); прямая запись в `body.position` требует самостоятельного `reindex_shapes_for_body`.
- PhysicSystem-style `check_collision(rect, ...)` сохранён в PymunkSystem (по списку видимых коллайдеров) — для LOS врагов и F3.
- Итоговая проверка: headless-смоук (SDL dummy) — 8 сценариев / 47 проверок, все PASS (временный файл удалён после прогона): падение/приземление/прыжок (bottom=640=ground ровно, vel_y=0, подъём ~154px), ratio gravity_scale 0.200, пуля-здание on_touched→destroy, weapon used_collision toggle, sit/stand_up без проваливания, LOS clipline, destroy_all+пересоздание, синхронизация x/y/rect с телами. ruff check/format чистые.

---

## Что правим (план от 2026-12-21, согласован с пользователем)

### Баги
1. **Утечка слушателей событий.** Сеттер `event_listener` в EventMixin регистрирует новый список в EventsSystem, но старый никогда не unregister'ится. В FlappyBird: `__init__` вешает JUMP→restart_scene, `run()` перезаписывает на MENU→toggle, `on_plane_dead` — снова JUMP; все старые остаются живыми. Нужно `EventsSystem.unregister(...)` + вызов из сеттера.
2. **saveload.** `__id__`/`__ref__` строятся на Python `id()` — нестабильно между запусками, ссылки не резолвятся после перезагрузки; камера создаётся в конце `create_objects_from_json`, поэтому ссылки на неё ломаются. Использовать `BaseMixin._id` (uuid4).
3. **Аудио-вариации.** `_apply_variations` мутирует громкость у общего кэшированного `Sound`, после чего `play_sound` сразу перетирает её через `set_volume(final_volume)` — вариации не работают / протекают в кэш.
4. Мелочи: `pyclbr.Function` в `utils/types.py` и `timer_mixin.py` → `typing.Callable`; RenderSystem не обрабатывает action `"extend"`; двойной `_init_audio_mixin()` у Plane; `storage.player` не выставляется в flappy-сцене (camera.target=None).

### Физика (ядро движка) — пункты 5–7 закрыты миграцией на pymunk (2026-12-21)
5–7. Старая `PhysicSystem` (`apply_gravity` с битым детектом земли, порядок collide→gravity, O(n²) коллизий) удалена. Вместо неё PymunkSystem: солвер pymunk (интегрировать → решить), детект земли сегментным запросом (ближайшая опора) + snap на кромку, broadphase внутри pymunk.

### Производительность
8. `update_visible_objects` (`elem in visible_objects`) и `update_render_objects` (`obj not in new_render_objects_list`) — O(n²) по спискам, вызываются при каждом сдвиге render-зоны камеры → перейти на set. Профайлер уже есть: `game/game_profile.prof`.

### Архитектура
9. SceneManager вместо захардкоженного FlappyBird в main.py (start/game/gameover как сцены).
10. Единый источник истины по спискам объектов: `storage.render_objects_list` правится вручную параллельно с регистрацией в системах.
11. `Building.is_movement_enabled` — мутабельное состояние на классе → перенести в сцену/уровень.
12. Уровни: per-class `to_dict`/`from_dict` вместо `CLASS_REGISTRY` + `cls(**attrs)` (падает на лишнем ключе); roundtrip-тест.
13. Тесты (pytest): физика, ObservableList, Timer, roundtrip сейва.

### Косметика
14. Мёртвый код: `GAME_STATE.IS_PAUSED`, `LEVEL_STATE`, `EventsSystem.check_key`, `generate_ai_documentation` (TODO).
15. Цвет неба захардкожен в `RenderSystem.render` → в settings; в `.gitignore` нет `.ruff_cache`; `Event` — dataclass с ручным `__init__`.

## Правила работы в этом проекте
- Не запускать тесты и тяжёлые typecheck — пользователь прогоняет их сам.
- Коммиты/ветки не трогать без явной просьбы.
- Комментарии в коде — на русском.