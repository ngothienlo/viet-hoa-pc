# Chữ trong ảnh

Mã nằm ở `tools/images/`. `build_patch.py` gọi lúc tạo bản vá, vẽ lên ảnh lấy từ bản cài của người chơi. Repo không chứa ảnh của game.

## Luật: giữ kiểu chữ gốc

Chữ Việt phải cùng kiểu với chữ gốc: dáng, bề ngang, nét nhọn, viền, màu. Trước khi thêm hay sửa một nhãn, phóng to chữ gốc và đặt cạnh bản Việt để so. Không thay bằng font «gần giống».

| Chữ gốc | Cách dựng |
| --- | --- |
| Nhãn vàng, cam; «Passed», «Rejected»; «Next Episode» | Arial Black (`ariblk.ttf`). Font thiếu nhiều chữ Việt, nên `black_letters.py` lấy dấu từ nét của chính font, rồi kéo nhọn chân chữ đầu và đầu nét sổ. Màu đọc từng hàng từ chữ gốc. |
| Bảng tên người nói | `NEW_FONT` của game, ghép bằng `font/glyphs.py`, tô đậm, bóng đen. |
| Tiêu đề tập | `NEW_FONT` ép ngang, thêm nét chân ở góc trái trên của nét sổ, khối nổi, quầng sáng. |
| Tiêu đề tập, chế độ Etna | Như trên, nhưng xé nhọn nét sổ, làm sần mép, màu lửa. Không kéo nhọn nét cong vì trông như dấu nặng. |
| Lời dẫn | TeX Gyre Chorus, cùng nét với Zapf Chancery của ảnh gốc. |
| `DAMAGE`, `TOTAL` | Arial đậm nghiêng. |
| `PLAYER TURN`, `GAME OVER`… | Times nghiêng, làm dày, giãn chữ. |
| `Miss` | Arial Black bè ngang 1,3 lần, giãn chữ, màu xám chuyển theo hàng gốc. |
| Bài hát Trăng Đỏ | Comic Sans đậm ghép dấu như Arial Black, màu chuyển theo bảng màu gốc. |

Font hệ thống lấy từ Windows của người chơi. Máy thiếu một font thì các ảnh giữ tiếng Anh, trừ bảng tên. `tools/images/fonts/` chứa TeX Gyre Chorus, kèm giấy phép GUST (cho phép phát hành lại).

## Ảnh nằm ở đâu

Ảnh `.TX2` và file con ảnh có header 16 byte: rộng, cao, kiểu. Kiểu 0 là DXT1, 2 là DXT5, 3 là 32 bit (xanh, lục, đỏ, alpha), 16 là 4 bit kèm bảng 16 màu.

| Nơi | Nội dung | Script |
| --- | --- | --- |
| `ANM01`, `02`, `08`, `10`, `12`, `14`, `16`, `31`… trong `SUBDATA.DAT` | Lời dẫn, tên tập ở cảnh kết, bài hát, tên chiến hạm | `anm_text.py` (có mô tả cấu trúc file) |
| `NEW_BG051`–`068`, `071` trong `SUBDATA.DAT` | Ảnh tiêu đề tập, «Next Episode» | `title_cards.py` |
| `START.DAT`, file con 94 | Bảng tên người nói | `nameplates.py` |
| `START.DAT`, file con 14, 74, 77, 79, 82, 83, 85, 88, 89, 90, 92, 93 | Nhãn giao diện | `ui_labels.py` |

`anm_text.py` nhận ra ảnh bằng mã băm MD5, nên 12 file dùng chung một ảnh tên tập chỉ cần khai báo một lần.

## Khung chữ

- Nhãn giao diện: exe giữ khung của từng nhãn. Chữ Việt phải nằm trong khung cũ, trừ nhãn in sẵn trên một bảng lớn (có `width`).
- Lời dẫn: khung nằm trong file `ANM`, script sửa được, nên dòng Việt dài ngắn tùy ý, tối đa 250 điểm ảnh.
- Ảnh tiêu đề: chỉ khối 4×4 có thay đổi mới nén lại.

## Khối đã sửa phải nén lại

Bảng của archive ghi cỡ sau giải nén của từng file `ANM`. File ghi vào không được dài hơn cỡ đó. Bản đầu tiên ghi khối `IMY` không nén, `ANM08`, `ANM31` dài hơn vài chục byte, và game văng `0xC0000005` một lúc sau. `startdat.pack_block()` nén lại mọi khối đã sửa; `test_images.py` kiểm điều này.

## Giữ tiếng Anh

Tên viết tắt của chỉ số (`Hp`, `Atk`, `Lv`, `Exp`, `Mana`…), `ADD`, `BONUS`, `SPECIAL`, `LONG`, `TIME`, `Hit!`, `LOCK ON`. Danh sách tên trong phần credits. Ảnh quảng cáo Thursday (`NEW_BG075`, `076`), «Etna's Q&A Corner» (`132`), ảnh ký ức (`098`–`150`). Các ảnh bản cũ `BGxxx` và file con 13, 15–19, 26.

## Kiểm tra

```powershell
.\.venv\Scripts\python.exe games\disgaea-pc\tools\images\test_images.py
```
