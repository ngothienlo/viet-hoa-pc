# Pipeline

Thư mục game này là `games/disgaea-pc/`. Lệnh chạy từ thư mục gốc repo. Làm trên bản cài hợp pháp, bản Steam, app id 405900.

Game không dùng Unity. Đây là bản PC của *Disgaea: Afternoon of Darkness* (PSP), exe 32 bit, OpenGL.

## Chữ nằm ở đâu

| File | Có gì |
| --- | --- |
| `DATA.DAT` (1,6 GB) | Archive `PSPFS_V1`: bản đồ, ảnh, nhạc, giọng nói, font `NEW_FONT`. Chỉ đọc, không sửa. |
| `SUBDATA.DAT` (51 MB) | Archive `PSPFS_V1`: ảnh nền, hoạt ảnh, và `START.DAT`. |
| `dis1_st.exe` | Chuỗi giao diện. Không có DRM, không ký số. |

`START.DAT` là một file 115 MB cắt thành 882 khối 128 KB, mỗi khối nén kiểu `IMY` (`tools/startdat.py`). Ghép lại thì được 98 file con. File con có chữ:

| Số | Nhóm trong CSV | Nội dung |
| --- | --- | --- |
| 0 | `SCRIPT` | Lời dẫn «tập sau» của Etna. Không dài hơn câu gốc được. |
| 1 | `TALK` | Mọi hội thoại. 1.520 đoạn, dài ngắn tùy ý. |
| 41, 42 | `SKILL`, `JOB` | Kỹ năng, nghề của Chuyên gia |
| 44, 47 | `CHAR`, `CHARHELP` | Tên và danh hiệu nhân vật, mô tả loài |
| 48 | `ITEM` | Vật phẩm |
| 49, 50 | `MAP`, `GEO` | Khu vực, hiệu ứng Geo |
| 55, 57 | `ASSEMBLY`, `WISH` | Đề án nghị viện, điều ước |
| 58 | `CLASS` | Giới thiệu lớp nhân vật |
| 59, 60 | `MUSIC`, `GEOCUBE` | Nhạc, Geo Cube |

File con 43, 45, 46 là bảng nhân vật tiếng Nhật, Trung, Hàn. File con 52 là tên ngẫu nhiên, giữ nguyên.

Mỗi mục của archive có bốn trường: tên (40 byte), kích thước sau giải nén, kích thước, vị trí. Ghi sai kích thước sau giải nén của `START.DAT` thì game văng lúc mở.

## Mã chữ

Game lưu chữ tiếng Anh bằng Shift-JIS chữ rộng: `Ｌａｈａｒｌ`, mỗi chữ hai byte. CSV lưu `Laharl`. Trong exe, mã định dạng (`%d`, `%s`), tên nút `L1`, `R1` và xuống dòng là ASCII một byte. CSV ghi nút là `{L1}`, `{R1}`.

Shift-JIS không có chữ Việt, nên 134 chữ Việt mượn mã của 134 chữ Kanji hiếm. Xem `font.md`.

## Hội thoại

Mỗi đoạn là mã lệnh xen với chữ:

| Mã | Nghĩa |
| --- | --- |
| `01 <chữ> 00` | Một dòng |
| `02` | Sang trang |
| `03` | Hết lời |
| `05 <số>` | Nhân vật nói (bảng `CHAR`, cột id ở byte 86) |
| `08 <số>` | Bảng tên người nói: hàng trong ảnh tên nhân vật, cộng 1 |
| `14 01 <chữ> 00` | Một lựa chọn |

Mỗi trang là một dòng CSV, id `TALK/<đoạn>/<trang>`. Cột `context` ghi người nói, đọc từ mã `05` và `08`. Câu dịch viết liền một dòng. Script tự chia tối đa 3 dòng, mỗi dòng không quá 950 đơn vị, ưu tiên ngắt sau dấu câu và không tách các từ ghép trong `GLUED` (`tools/layout.py`).

## Trích câu

```powershell
.\.venv\Scripts\python.exe games\disgaea-pc\tools\extract_strings.py
.\.venv\Scripts\python.exe tools\validate_locale.py games\disgaea-pc
```

Ghi 10.023 câu. Câu đã dịch mà câu gốc không đổi thì giữ nguyên. Cột `context` có `(≤N)` nghĩa là tối đa N chữ.

Trong exe, chỉ trích hai khối chuỗi của bản tiếng Anh, và chỉ chuỗi có con trỏ trong bảng `.reloc`. Khối tiếng Anh nằm lẫn trong phần tiếng Nhật (`0x1447F0`–`0x149700`) không dùng khi chơi tiếng Anh.

## Gộp bản dịch

```powershell
.\.venv\Scripts\python.exe games\disgaea-pc\tools\apply_fixes.py --dry-run lo1.tsv
.\.venv\Scripts\python.exe games\disgaea-pc\tools\apply_fixes.py --same lo1.tsv
```

File TSV: `id<TAB>câu Việt`. Script loại câu lệch `%d`, `%s`, quá dài, hoặc có chữ game không vẽ được.

## Áp vào game

Launcher gọi `tools/build_patch.py` khi bấm Áp dụng. Mất khoảng 5 giây.

1. Đọc file gốc qua bản sao lưu của launcher.
2. Ghi câu Việt vào `START.DAT`. Khối đã sửa được lưu không nén, vì game đọc được cả hai kiểu. Bảng hội thoại dài hơn chỗ cũ thì chuyển xuống cuối `START.DAT`.
3. Vẽ chữ Việt vào bản sao của `NEW_FONT_6.TX2`, thêm vào cuối `SUBDATA.DAT`.
4. Vá `dis1_st.exe` (`tools/exe_patch.py`): kiểm SHA-256 trước, thêm section `.vh` chứa mã, bảng chữ Việt và các chuỗi dài hơn chỗ cũ.
5. Ghi ra hai file `SUBDATA.DAT` và `dis1_st.exe`, rồi đọc lại để kiểm.

Chạy tay:

```powershell
.\.venv\Scripts\python.exe games\disgaea-pc\tools\build_patch.py "<thư mục cài>" "<thư mục ra>"
```

Bản vá gắn với đúng một bản exe. Game cập nhật thì script báo không khớp và dừng. Khi đó phải dò lại các địa chỉ trong `exe_patch.py`.

Người chơi để ngôn ngữ của game trên Steam là English.

## Chưa dịch

Chữ vẽ sẵn trong ảnh: lời dẫn mở đầu, bảng tên người nói, `PLAYER TURN`, `GAME OVER`, nhãn `Hp`, `Atk`, `Bonus`, `Passed`, `Rejected`, menu `Item`, `Equip`, `Status`. Ảnh nằm trong các file con 13–19, 26, 74–93 của `START.DAT` và trong `DATA.DAT`.

## Không commit

`DATA.DAT`, `SUBDATA.DAT`, exe, `patch/` (trừ `.gitkeep`), `config.json`.

## Đã chạy thử

2027-01-01, bản Steam (#35), chạy trên một bản sao của game:

- Xem được, chữ đúng: màn hình chính, Cài đặt, màn tải, cảnh mở đầu, menu chính, Vật phẩm, Trang bị, Chỉ số, hướng dẫn mua đồ, lời thoại nhiều NPC, danh sách lựa chọn của Longinus, Hồ sơ sưu tập.
- Chiến đấu (Tập chiến đấu 1): cảnh thoại trước trận, hướng dẫn, chọn quân xuất trận, menu lệnh, chọn mục tiêu, đánh. Chưa xem màn kết quả sau trận.
- Chọn khu vực, Nghị viện (danh sách đề án, tạo nhân vật), Bảo giới (menu, chọn món đồ), cửa hàng (mua), bệnh viện. Mấy màn này mở bằng menu thử gắn tạm vào lời NPC, chỉ có trong bản thử.
- Khung menu ở bệnh viện lấy bề rộng theo dòng đầu. Dòng sau dài hơn dòng đầu thì tràn khung, nên hai dòng phải dài ngang nhau («Chữa thương», «Nhận quà»).
- Khung tiêu đề ôm sát mép phải của chữ vì game làm tròn bề rộng; chữ không tràn.
- Chưa xem: chế độ Etna, Đấu mạng.
- Nhãn vẽ sẵn trong ảnh (`Item Bag`, `Warehouse`, `Sort`, `Weapon Mastery`, `Fire`) vẫn là tiếng Anh.
