# Font

## Game có font gì

Mọi chữ khi chơi tiếng Anh vẽ bằng `NEW_FONT` trong `DATA.DAT`:

- `NEW_FONT.FFM`: số chữ (7.548), rồi mã UTF-8 của từng chữ, xếp tăng dần. Thứ tự trong bảng là thứ tự ô.
- `NEW_FONT_1.TX2` … `_6.TX2`: ảnh RGBA 1024×2048, ô 40×40, 25 cột, 51 hàng. Game cộng 4 vào tọa độ y của mọi ô.

Font có `à á â ã è é ê ì í ò ó ô õ ù ú ý`, thiếu `ă đ ĩ ũ ơ ư` và mọi chữ hỏi, nặng, hai dấu.

`NEW_FONT_C`, `NEW_FONT_K` là font Trung, Hàn. `FONT1.ARC` và các file con 4–11 của `START.DAT` là font cũ của bản PSP.

## Mượn mã

Game đổi chữ Shift-JIS → UTF-16 → UTF-8 rồi tra `NEW_FONT.FFM`. Chữ Việt không có trong Shift-JIS, nên mỗi chữ mượn mã của một chữ Kanji hiếm ở trang 6 (`DONORS` trong `tools/textcodec.py`), và ô của chữ Kanji đó được vẽ lại thành chữ Việt. Nhờ vậy `NEW_FONT.FFM` không phải sửa, và chỉ một trang ảnh thay đổi.

Trang 6 đã vẽ nằm trong `SUBDATA.DAT`. Exe nạp font theo số thứ tự file, có kèm số archive. Một ô trong bảng số này (`0x555E48`, mục `0x2500`) được trỏ sang file mới. `DATA.DAT` giữ nguyên.

## Ghép chữ

`tools/font/glyphs.py` lấy thân chữ và dấu sắc, huyền, ngã, mũ từ chính font gốc. Dấu hỏi, nặng, trăng, móc và gạch của đ được vẽ thêm ở cỡ 8 lần.

- Với â, ê, ô: sắc, huyền, hỏi nằm bên phải đỉnh mũ. Ngã nằm giữa, phía trên.
- **Với ă: dấu thanh nằm giữa, ngay trên dấu trăng.** Không đặt lệch phải như â.
- Chữ hoa có dấu trên bị ép thấp, như font gốc làm với `À`, `Ê`.
- Ô không đủ cao cho chữ nặng và chữ hai dấu. Chữ nặng vẽ cao hơn 5 điểm ảnh, chữ hai dấu vẽ thấp hơn 2. Exe dời lại đúng chân dòng khi vẽ.

## Bề rộng chữ

Trong exe, chữ ASCII có bảng bề rộng (`0x50BD60`), chữ khác luôn rộng 22/40. Menu lại đo khung bằng hàm khác (`0x4F3800`). `tools/exe_patch.py` rẽ bốn chỗ để chữ Việt dùng bề rộng và luật dãn chữ của chữ gốc: `ế` như `e`, `ơ` và `ư` cộng thêm 3 cho phần móc.

Thiếu chỗ rẽ ở `0x4F3800` thì khung menu hẹp hơn chữ.

## Xem thử

`patch_font.build()` trả ảnh trang 6. Muốn xem từng chữ thì gọi `Composer.glyph()` trong `glyphs.py`.
