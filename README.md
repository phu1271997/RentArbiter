# RentArbiter — Trọng tài hoàn cọc thuê nhà phi tập trung

> Một **Intelligent Contract** trên GenLayer biến mỗi tranh chấp tiền cọc thuê nhà thành một phán quyết AI on-chain: validators đọc thẳng bằng chứng trên web, phân biệt **hao mòn tự nhiên** với **hư hỏng do người thuê**, rồi chia cọc theo tỷ lệ kèm lý do.

---

## 1. Bài toán

Giữ tiền cọc vô lý là **tranh chấp số một** giữa chủ nhà và người thuê. Chủ nhà viện lý do "hư hỏng" mơ hồ để khấu trừ; người thuê không có toà trung lập nào đủ nhanh và đủ rẻ để phân xử. Ranh giới giữa *"vết xước này là hao mòn bình thường"* và *"đây là phá hoại phải đền"* là một **phán quyết chủ quan** — đúng loại bài toán mà luật sư và toà án mất nhiều tháng để giải.

## 2. Vì sao dự án này CHẾT nếu không có GenLayer

Phán quyết cốt lõi đòi hỏi hai thứ mà **Solidity không bao giờ làm được**:

1. **Đọc bằng chứng phi cấu trúc trên web** — ảnh, video, biên bản bàn giao tại link công khai. Contract tự `gl.nondet.web.render` các link này on-chain, không cần oracle, không cần trung gian.
2. **Suy luận chủ quan có ngữ cảnh** — "hao mòn hợp lý" so với "hư hỏng do lỗi người thuê" là phán đoán kiểu con người. LLM tại tầng đồng thuận của GenLayer biến phán đoán đó thành kết quả thực thi được trên chuỗi.

Bỏ phần AI + web đi, dự án không còn là gì cả — không có cách nào "chấm" được một bức ảnh căn hộ bằng smart contract truyền thống. **AI là trái tim, không phải gia vị.**

## 3. Kiến trúc

```
┌─────────────┐   genlayer-js    ┌──────────────────────────┐
│  Frontend   │ ───────────────▶ │  RentArbiter (Python IC) │
│ (index.html)│ ◀─────────────── │      trên GenLayer       │
└─────────────┘   đọc state      └───────────┬──────────────┘
                                             │ adjudicate()
                                             ▼
                              ┌──────────────────────────────┐
                              │  AI Jury (validators)         │
                              │  • web.render(bằng chứng)     │
                              │  • LLM phân biệt wear vs damage│
                              │  • validator_fn kiểm Ý NGHĨA   │
                              └──────────────────────────────┘
```

**Vòng đời một lease (state machine):**

```
OPEN ──submit_moveout──▶ MOVEOUT ──open_dispute──▶ DISPUTED
                                                      │ adjudicate (AI Jury)
                                                      ▼
                                    RESOLVED ──withdraw×2──▶ CLOSED
```

### Điểm nhấn về chất lượng đồng thuận

`validator_fn` **không** chỉ kiểm JSON đúng schema. Nó:
- Ép **bất biến số học**: `landlord_award + tenant_refund == deposit`, không âm, không vượt mức đòi khấu trừ.
- Chạy lại LLM của chính validator để **tự đánh giá độc lập** số tiền khấu trừ hợp lý.
- Chỉ đồng thuận khi hai phán quyết **cùng nghiêng về một phía** và lệch nhau **không quá 15% tiền cọc**.

Nghĩa là hai validator ra phán quyết "khác nhau về định dạng nhưng cùng ý nghĩa" vẫn đồng thuận, còn hai phán quyết "đúng schema nhưng trái ngược về kết luận" thì bị từ chối. Đây chính là ranh giới chất lượng mà chương trình chấm điểm yêu cầu.

## 4. Cấu trúc thư mục

```
RentArbiter/
├── contracts/
│   ├── rent_arbiter.py      # Intelligent Contract chính
│   └── storage_test.py      # contract sanity, deploy trước để test môi trường
├── frontend/
│   ├── index.html           # dApp single-file, gọi thật qua genlayer-js
│   └── src/config.js        # địa chỉ contract sau deploy
├── tests/
│   └── test_rent_arbiter.py # happy path + edge cases
├── scripts/
│   └── deploy.sh            # deploy lên testnet/localnet
├── docs/
│   ├── ARCHITECTURE.md
│   ├── COMMON_ERRORS.md     # 7+1 rule deploy GenLayer
│   └── samples/             # 3 kịch bản mẫu để demo
├── CHANGELOG.md
└── README.md
```

## 5. Deploy lên testnet — từng bước

### Chuẩn bị
1. Cài CLI: `npm install -g genlayer`
2. Lấy testnet GEN tại faucet: https://www.genlayer.com/testnet
3. Tạo/nhập account: `genlayer keygen` (hoặc import ví có sẵn)

### Cách A — Qua GenLayer Studio (nhanh nhất, khuyến nghị để demo)
1. Mở https://studio.genlayer.com/run-debug
2. **Settings → Reset Storage → Confirm**, rồi hard refresh (Cmd/Ctrl+Shift+R).
3. Deploy `contracts/storage_test.py` trước → xác nhận `Result: SUCCESS`.
4. Deploy `contracts/rent_arbiter.py`.
5. Copy địa chỉ contract → dán vào `frontend/src/config.js` (`CONTRACT_ADDRESS`), đặt `CHAIN = "studio"`.

### Cách B — Qua CLI lên testnet
```bash
cd RentArbiter
bash scripts/deploy.sh testnet-asimov   # hoặc 'localnet'
```
Copy địa chỉ in ra → dán vào `frontend/src/config.js`.

## 6. Chạy frontend

```bash
cd RentArbiter/frontend
npx serve .        # hoặc: python3 -m http.server 8000
```
Mở trình duyệt → **Kết nối ví** → đi qua 4 bước: Mở hợp đồng → Trả nhà & bằng chứng → Phân xử → Tra cứu phán quyết.

Deploy live (Vercel/Netlify): trỏ thẳng vào thư mục `frontend/`. Nhớ cập nhật `src/config.js` trước khi build.

## 7. Luồng demo end-to-end

1. **Chủ nhà** mở lease, ký quỹ cọc `100000`, nộp link ảnh lúc bàn giao.
2. **Người thuê** trả nhà, nộp link ảnh tình trạng lúc đi.
3. Một bên **mở tranh chấp**, chủ nhà đòi khấu trừ `40000`.
4. **Triệu tập AI Jury** → validators đọc cả hai bộ ảnh, phân biệt hao mòn vs hư hỏng.
5. Phán quyết hiện ra: ví dụ trả người thuê `85000`, giao chủ nhà `15000`, kèm lý do bằng tiếng người.
6. Hai bên **rút phần của mình** (pull-payment).

Xem 3 kịch bản dựng sẵn trong `docs/samples/`.

## 8. Test

```bash
gltest tests/test_rent_arbiter.py
```
Bộ test phủ state machine, phân quyền, các edge case (deposit = 0, khấu trừ vượt cọc, người ngoài không được can thiệp) và **bất biến bảo toàn tiền cọc** sau phán quyết.

## 9. Tài liệu thêm

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — sơ đồ chi tiết, mô hình dữ liệu, thiết kế đồng thuận.
- [`docs/COMMON_ERRORS.md`](docs/COMMON_ERRORS.md) — 7+1 rule tránh lỗi deploy GenLayer.

---

*RentArbiter được xây cho GenLayer testnet Bradbury. GenLayer đang ở giai đoạn testnet — chi tiết mạng có thể thay đổi; kiểm chứng tại docs.genlayer.com trước khi deploy.*
