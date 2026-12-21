# Dàn ý báo cáo (P1-8)

Bản nháp ngày 22/12/2026, chưa theo mẫu của khoa. Hạn: nháp 3/1, nộp 13/1/2027. Cột "Nguồn" là file trong repo chứa nội dung và số liệu cho mục đó.

**Tên đề tài:** Development of an Intelligent Web-Based System for Detecting and Analyzing Emerging Topics in Vietnamese Online News

## Mở đầu: tóm tắt

Bài toán, cách làm, ba số liệu chính (từ khóa 66%, gom chủ đề 92%, điểm trend so với đếm bài) và hạn chế chính. Viết sau cùng.

## Chương 1. Giới thiệu

| Mục | Nội dung | Nguồn |
|---|---|---|
| 1.1 Bối cảnh và lý do | Nhiều báo đưa cùng một sự kiện; người đọc khó thấy chủ đề nào đang nổi | viết mới |
| 1.2 Mục tiêu | Phát hiện, gom và xếp hạng chủ đề đang nổi. Không dự đoán tương lai | README.md |
| 1.3 Phạm vi | 4 báo, 5 chuyên mục, 20 RSS feed; chỉ tiêu đề và mô tả; web 3 trang | README.md, NLP_HANDOVER.md ("Full text") |
| 1.4 Đóng góp | Hệ thống chạy được từ RSS đến web; so sánh phương pháp trên dữ liệu chấm tay | viết mới |

## Chương 2. Cơ sở lý thuyết và công trình liên quan

| Mục | Nội dung | Nguồn |
|---|---|---|
| 2.1 Phát hiện và theo dõi chủ đề | Gom tin theo dòng thời gian (Allan 1998, Yang 1998, Miranda 2018) | REFERENCES.md |
| 2.2 Xử lý tiếng Việt | Tách từ, TF-IDF, embedding (PhoBERT, Sentence-BERT) | REFERENCES.md |
| 2.3 Phát hiện xu hướng | Burst detection, BERTrend, BERTopic: nêu là liên quan, không cài đặt | REFERENCES.md |
| 2.4 Độ đo đánh giá | Precision theo cặp, precision@k, Cohen's kappa; vì sao không dùng BCubed | REFERENCES.md |

Phải đọc bài gốc trước khi viết về kết quả của bài đó: danh sách tham khảo mới chỉ kiểm tra tên, tác giả và năm.

## Chương 3. Dữ liệu

| Mục | Nội dung | Nguồn |
|---|---|---|
| 3.1 Thu thập | RSS 15 phút một lần, chuẩn hóa, khử trùng lặp | collector/README.md |
| 3.2 Chạy thử 7 ngày | 21–28/11: độ phủ, trùng lặp, lỗi, độ dài mô tả | FEED_TRIAL.md |
| 3.3 Dữ liệu dùng đánh giá | 4.833 bài của tuần chạy thử và các bài sau đó; các khoảng collector bị gián đoạn | FEED_TRIAL.md, labels/README.md |

## Chương 4. Thiết kế và phương pháp

| Mục | Nội dung | Nguồn |
|---|---|---|
| 4.1 Kiến trúc | Sơ đồ: collector → pipeline → PostgreSQL → API → web | RUN_GUIDE.md, PIPELINE_HANDOFF.md |
| 4.2 Tiền xử lý và từ khóa | underthesea, stopword, TF-IDF | NLP_HANDOVER.md |
| 4.3 Gom chủ đề | Single-pass, cosine, ngưỡng 0,40 và 0,55, giới hạn 48 giờ | CLUSTERING_HANDOVER.md |
| 4.4 Điểm xu hướng | Công thức, trạng thái, mức tăng, số bài tối thiểu | TRENDS_HANDOVER.md |
| 4.5 Cơ sở dữ liệu và API | Bảng chính, 4 endpoint và từ khóa nổi bật | SCHEMA_REVIEW.md, API.md |
| 4.6 Giao diện | 3 trang, ảnh chụp màn hình | UI_STRUCTURE.md, FRONTEND_HANDOVER.md |

## Chương 5. Thực nghiệm và đánh giá

Mỗi mục viết theo thứ tự: câu hỏi, cách chấm (quy tắc viết trước khi chấm), bảng kết quả, nhận xét, giới hạn.

| Mục | Kết quả chính | Nguồn |
|---|---|---|
| 5.1 Từ khóa | 9 phương pháp; không tách từ còn 34%, đang dùng 66%, kiểu KeyBERT 72% | NLP_HANDOVER.md |
| 5.2 Gom chủ đề: chọn ngưỡng | Từ 49% lên 86% trên tuần chạy thử, 92% trên chủ đề của app | CLUSTERING_HANDOVER.md, labels/README.md |
| 5.3 Gom chủ đề: so phương pháp | HDBSCAN, agglomerative, DBSCAN, KMeans, embedding | CLUSTERING_HANDOVER.md |
| 5.4 Điểm xu hướng so với đếm bài | precision@10: 0,78 và 0,72 (người 1); 0,68 và 0,50 (người 2) | labels/README.md |
| 5.5 Bỏ từng thành phần | Độ mới ảnh hưởng nhất; tăng trưởng ảnh hưởng ít nhất | TRENDS_HANDOVER.md |
| 5.6 Kiểm thử hệ thống | Test tự động (collector 38, backend 78, frontend 81), luồng đầy đủ khi một feed lỗi | PLAN.md, RUN_GUIDE.md |

## Chương 6. Kết luận

**6.1 Đã làm được.** Trả lời lại mục tiêu ở 1.2.

**6.2 Hạn chế.**

- Phần lớn việc chấm chỉ có một người; người chấm thứ hai trên bộ cặp đầu chỉ đồng ý ở mức thấp (kappa 0,18).
- Chưa đo được recall đáng tin.
- Con số 92% đo ngay sau khi gom lại toàn bộ; các bài được thêm dần sau đó chưa đo.
- Chủ đề tối đa 48 giờ, nên khoảng 7 ngày hiếm khi có mức tăng.
- Một số chủ đề gom các sự kiện gần nhau.
- Trọng số của điểm chưa được tối ưu.

**6.3 Hướng phát triển.** Lấy toàn văn; embedding; học trọng số từ dữ liệu chấm; burst detection; nối các chủ đề dài hơn 48 giờ.

## Phụ lục

Cách cài và chạy (RUN_GUIDE.md), quy tắc chấm (labels/README.md), phân công (TASKS.md).

## Việc cần làm trước khi viết

- [ ] Lấy mẫu báo cáo của khoa: cấu trúc, số trang, ngôn ngữ, kiểu trích dẫn.
- [ ] Nhờ người thứ hai chấm bộ `app_pairs.xlsx` để kiểm tra con số 92%.
- [ ] Chụp ảnh ba trang web khi dữ liệu đầy đủ.
- [ ] Vẽ sơ đồ kiến trúc và pipeline.
