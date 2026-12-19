# Nâng chất lượng X-Studio

Ngày: 2026-12-19. Phạm vi: video giới thiệu, hướng dẫn và bài học có nguồn. Chưa thay đổi chính sách xuất bản, nhà cung cấp mặc định hay máy đang chạy.

## Nguồn đối chứng

- [Main a58129f](https://github.com/www-donghanhcungban-org/X-Studio/commit/a58129fe7875a4714ea201dc2cdbda0cb23fc723), [Verify factory](https://github.com/www-donghanhcungban-org/X-Studio/actions/runs/45810412718).
- [Hai video DHCB 4K/60 giây](../VALIDATION.md#website--video-và-hai-video-đồng-hành-4k-2026-10-11) là bản đã dựng, không phải bằng chứng trải nghiệm trên điện thoại hoặc thao tác sau đăng nhập.
- [PR #20](https://github.com/www-donghanhcungban-org/X-Studio/pull/20) chứa bộ nối VieNeu, giọng Ngọc Huyền và các phần liên quan Shorts. Đối chiếu từng lát trên main mới; không gộp nguyên PR. Báo cáo ASR trên hai clip khoảng 17 giây không thay thế bài nghe so sánh với Edge.
- [ADR-0015](../adr/0015-website-to-local-video.md): giữ trình duyệt khách, chỉ đọc, không xác thực hoặc thao tác ghi. [STORAGE.md](../STORAGE.md): hạn mức hiện không bao phủ Website → Video.

## Đợt 1: Phụ đề và giọng Việt

- [x] Sửa bộ chia cue Website → Video: không bỏ phần sau khi nhóm từ vượt hai dòng; giữ đầy đủ thứ tự, mốc dương, không chồng, độ rộng theo preset. TDD với nhóm ba định danh dài dù chưa quá 72 ký tự, câu Việt–Anh, số, từ rất dài và mốc sát nhau. Hai ca hồi quy tái hiện mất chữ trước khi sửa; 57 test website đạt sau sửa. Smoke FFmpeg 20 giây với âm mẫu: từ cuối xuất hiện 0/4 lần trước sửa, 4/4 lần sau sửa; MP4 giải mã đạt.
- [x] Nối tùy chọn thử VieNeu-TTS v3 Turbo, preset Ngọc Huyền qua worker cục bộ, cấu hình chỉ chủ máy đặt; Edge vẫn mặc định. Không truyền đường dẫn thực thi/cấu hình từ yêu cầu công khai, không tải model khi job chạy; ghim SDK, weights và preset; giữ hồ sơ quyền và chỉ dùng giọng dựng sẵn. [Model card](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo/blob/main/README.md).
- [ ] Cùng một lời và âm lượng: nghe mù Edge/VieNeu trên 3 mẫu (Việt, Việt–Anh, số/thuật ngữ); nghe trên điện thoại với ít nhất 5 người cho pilot; báo kết quả thô. Không đổi mặc định nếu có lỗi từ trọng yếu hoặc không thắng về khả năng nghe hiểu. Kiểm riêng mốc phụ đề từ audio thật, không ghi ASR/ước lượng thành mốc đã xác minh.

## Đợt 2: Hình ảnh chứng minh được thao tác

- [ ] Chọn một bài học DHCB công khai hoặc fixture cục bộ, làm đối chứng 60 giây. Cùng brief và dữ kiện cho hai bản. Không chạm production hay nội dung học viên.
- [ ] Quay màn hình demo và chụp trạng thái trước/sau theo hành trình cố định đã duyệt. Model chỉ tham chiếu mã bước; không phát selector, script hay lệnh tùy ý. Hiển thị kết quả trước, phóng đúng điểm thao tác, giữ đủ ngữ cảnh.
- [ ] Bố cục riêng 16:9 và 9:16. Preview 720p, xuất Full HD mặc định; 4K khi nguồn và mục tiêu thực sự cần. Không chấp nhận chữ bị cắt, overlay che nút hoặc mốc thoại không khớp. Tối ưu nhịp trước khi thêm hiệu ứng.
- [ ] Tách QC kỹ thuật và QC biên tập; hiển thị rõ chưa đo. Gói MP4, SRT/VTT, poster, kịch bản, nguồn và báo cáo phải thuộc cùng một revision, chỉ sẵn sàng khi đầy đủ. Kiểm browser desktop và điện thoại thật riêng với giả lập.

## Đợt 3: Tích hợp hệ sinh thái, có giới hạn

- [ ] Bao phủ dung lượng cả hai luồng: giữ chỗ có giới hạn, kiểm free space trước encode, không xóa asset đã duyệt hoặc đang dùng. Đo CPU/RAM/byte cực đại/thời gian; chạy lại chỉ dựng cảnh thay đổi.
- [ ] X-MCP gửi job, xem tiến độ và lấy artifact qua cổng hẹp có quyền riêng; X-Studio giữ queue, ngân sách và renderer. Không mở lệnh console tổng quát cho AI. Khóa chống trùng gắn với phiên bản nguồn, preset và yêu cầu. Không đặt credentials vào manifest.
- [ ] X-Workspace nhận nháp theo đích; X-Studio quản YouTube. Đổi video, caption, đích hoặc lịch thì duyệt lại. Không tự gửi lại khi kết quả chưa chắc. Chỉ thử với adapter giả cho tới khi có phê duyệt riêng.
- [ ] Sau khi pilot đạt: mẫu bài học/khóa DHCB từ giáo trình được duyệt; hướng dẫn X-Templates ghim bản phát hành; bài CAD từ bản vẽ giả. Không dùng dữ liệu công trình/tài khoản thật.

## Tiêu chí chấp nhận

Dữ kiện quan trọng và mọi bước có nguồn; không mất chữ, không cắt phụ đề/lời ở hai tỷ lệ; clip giải mã đủ. Áp dụng bộ nguồn/giọng đối chứng không gọi API trả phí, không có upload. Một yêu cầu lặp không tạo job mới, khởi động lại không mất nháp, cache không dùng nhầm giọng. Đưa từng lát lên CI và đánh giá đúng commit; xanh CI không thay thế kiểm chất lượng nghe/nhìn.
