# Disgaea PC

Việt hóa **Disgaea PC** bản Steam (app id 405900). Đây là một game trong repo, không phải tên repo.

Game dùng engine riêng của Nippon Ichi Software, không phải Unity. Ngôn ngữ chính thức không có tiếng Việt.

## Trạng thái

Issue #35. Đã dịch đủ 10.023 câu: cốt truyện, NPC, hướng dẫn, vật phẩm, kỹ năng và chuỗi giao diện trong exe. Font có đủ 134 chữ Việt. Chữ vẽ sẵn trong ảnh chưa dịch.

## Trong thư mục này

| Đường dẫn | Việc |
| --- | --- |
| `locale/vi/strings.csv` | Chuỗi dịch của game này. |
| `docs/pipeline.md` | Chữ nằm ở đâu, trích, gộp bản dịch, áp vào game. |
| `docs/font.md` | Font, cách mượn mã và ghép chữ Việt. |
| `docs/thuat-ngu.md` | Tên riêng, thuật ngữ, giới hạn độ dài. |
| `docs/van-phong.md` | Văn phong, bảng xưng hô. |
| `tools/extract_strings.py` | Trích câu tiếng Anh vào CSV. |
| `tools/apply_fixes.py` | Gộp file dịch (TSV) vào CSV, có kiểm tra. |
| `tools/build_patch.py` | Tạo bản vá từ bản cài của người chơi. Launcher gọi script này. |
| `tools/pspfs.py`, `startdat.py`, `gametext.py`, `textcodec.py` | Đọc, ghi archive, khối nén, bảng chữ, mã chữ. |
| `tools/exe_patch.py` | Vá bề rộng chữ và chuỗi giao diện trong exe. |
| `tools/font/` | Ghép và vẽ chữ Việt. |
| `tools/test_disgaea.py` | Kiểm tra các công cụ trên. |

## Bắt đầu

```powershell
.\.venv\Scripts\python.exe games\disgaea-pc\tools\extract_strings.py
.\.venv\Scripts\python.exe tools\validate_locale.py games\disgaea-pc
```

Mở launcher, chọn Disgaea PC, bấm Áp dụng. Trên Steam, để ngôn ngữ của game là English.

## Bản quyền

Disgaea và nội dung game thuộc Nippon Ichi Software, Inc. / NIS America, Inc. Thư mục này chỉ lưu bản dịch và ghi chú cho bản cài hợp pháp.
