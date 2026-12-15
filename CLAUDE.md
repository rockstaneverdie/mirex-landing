# Инструкции для Claude

## DXF-чертежи для резки (AutoCAD 2008)

Пользователь работает в **AutoCAD 2008**. Любые DXF-файлы всегда сохранять в одном проверенном формате:

- **DXF R12 (`$ACADVER` = `AC1009`)**, записанный вручную: секции HEADER (только `$ACADVER`), TABLES (LTYPE `CONTINUOUS`, слои `0` и `CUT`), ENTITIES, `EOF`. Окончания строк CRLF, кодировка ASCII.
- Контуры: замкнутые `POLYLINE`/`VERTEX`/`SEQEND` (дуги через bulge, группа 42), слой `CUT`. Без LWPOLYLINE, без размеров/текста, без `$INSUNITS` и других переменных R2000+.
- НЕ использовать `ezdxf.new("R2000")`/`doc.saveas()`: такие файлы AutoCAD 2008 отклоняет («Invalid or incomplete DXF input -- drawing discarded»).
- Эталон реализации: `valve-key/make_key.py` (ручная запись DXF R12). Единицы — мм.
- Перед выдачей проверять: чётное число строк, пары «код/значение», последняя запись `EOF`, файл читается `ezdxf.readfile` без ошибок аудита.
