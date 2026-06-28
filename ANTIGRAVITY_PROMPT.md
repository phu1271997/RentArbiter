# PROJECT CONTEXT PROMPT — RentArbiter (cho Antigravity IDE)

> Dán toàn bộ nội dung này vào Antigravity (hoặc bất kỳ AI IDE nào) để agent
> hiểu ngay dự án là gì, kiến trúc ra sao, và các ràng buộc kỹ thuật sống còn
> khi sửa/mở rộng code. Mục tiêu: agent không phá vỡ các quy tắc GenLayer và
> giữ đúng định hướng "đạt điểm unicorn 4–5".

---

## 1. Dự án này là gì

**RentArbiter** là một **Intelligent Contract** trên **GenLayer** (blockchain
Layer-1 đặt AI ở tầng đồng thuận, contract viết bằng Python, chạy được tác vụ
non-deterministic như gọi LLM và đọc web on-chain).

**Bài toán:** phân xử tranh chấp **tiền cọc thuê nhà**. Chủ nhà thường giữ cọc
với lý do "hư hỏng" mơ hồ; không có toà trung lập nào nhanh-rẻ. Ranh giới giữa
"hao mòn tự nhiên" (người thuê không đền) và "hư hỏng do người thuê" (phải đền)
là một **phán quyết chủ quan**.

**Cách giải:** mỗi tranh chấp được một **bồi thẩm đoàn AI phi tập trung** xét
xử on-chain. Validators tự `gl.nondet.web.render` đọc thẳng các link bằng chứng
(ảnh/video/biên bản lúc nhận và lúc trả nhà), dùng LLM phân biệt hao mòn vs hư
hỏng, rồi **chia cọc theo tỷ lệ kèm lý do**. Contract giữ cọc trong escrow và
giải ngân theo phán quyết bằng pull-payment.

## 2. Vì sao dự án CHẾT nếu không có GenLayer (one-line pitch)

> "Không smart contract truyền thống nào đọc nổi một bức ảnh căn hộ rồi phán
> 'vết này là hao mòn hay phá hoại' — phán quyết chủ quan trên dữ liệu web phi
> cấu trúc là thứ chỉ GenLayer làm được, và nó chính là toàn bộ sản phẩm."

AI + web access là **trái tim**, không phải gia vị. Nếu bỏ phần đó đi mà app
vẫn dùng được → thiết kế sai.

## 3. Cấu trúc thư mục

```
RentArbiter/
├── contracts/
│   ├── rent_arbiter.py      # Intelligent Contract chính (lõi sản phẩm)
│   └── storage_test.py      # contract sanity, deploy TRƯỚC để test môi trường
├── frontend/
│   ├── index.html           # dApp single-file, gọi thật qua genlayer-js
│   └── src/config.js        # CONTRACT_ADDRESS + CHAIN, điền sau khi deploy
├── tests/test_rent_arbiter.py
├── scripts/deploy.sh
├── docs/{ARCHITECTURE.md, COMMON_ERRORS.md, samples/SCENARIOS.md}
├── CHANGELOG.md
└── README.md
```

## 4. Vòng đời (state machine) — đừng phá

```
open_lease(payable) → OPEN
OPEN → submit_moveout_evidence → MOVEOUT
MOVEOUT → open_dispute(deduction) → DISPUTED
DISPUTED → adjudicate() [AI Jury] → RESOLVED
RESOLVED → withdraw × (tenant + landlord) → CLOSED
```

Các method ghi chính: `open_lease`, `add_movein_evidence`,
`submit_moveout_evidence`, `open_dispute`, `adjudicate`, `withdraw`.
View: `get_lease`, `get_total_leases`.

## 5. Thiết kế đồng thuận — phần quan trọng NHẤT để giữ điểm

Trong `adjudicate()`:
- `leader_fn`: render bằng chứng web → `exec_prompt(response_format="json")`
  trả `{landlord_award, tenant_refund, verdict, reason}`.
- `validator_fn`: **KHÔNG chỉ kiểm schema**. Nó:
  1. ép bất biến số học: `landlord_award + tenant_refund == deposit`, ≥ 0,
     `landlord_award ≤ deduction_claimed`;
  2. chạy lại LLM của validator để tự ước lượng mức khấu trừ hợp lý;
  3. chỉ đồng thuận khi hai phán quyết **cùng nghiêng một phía** và lệch
     **≤ 15% deposit**.

→ Khi mở rộng, TUYỆT ĐỐI không hạ validator xuống thành "chỉ kiểm JSON keys".
Đó là ranh giới giữa điểm 1 và điểm 4+ của chương trình.

## 6. RÀNG BUỘC KỸ THUẬT SỐNG CÒN (GenLayer) — agent phải tuân thủ tuyệt đối

1. **Dòng đầu file contract phải là** `# v0.2.16`, dòng 2 là comment
   `# { "Depends": "py-genlayer:..." }`.
2. **KHÔNG** gán `TreeMap()` / `DynArray()` trong `__init__` — GenVM tự khởi tạo rỗng.
3. **KHÔNG** dùng `float` trong chữ ký method public — dùng `int` (nhân 100 nếu cần lẻ).
4. Kiểu public hợp lệ chỉ gồm: `str,bool,bytes,int`, sized ints (`u8..u256`,`i8..i256`),
   `Address`, `DynArray[T]`, `TreeMap[K,V]`. KHÔNG `list`/`dict`/generic chưa instantiate/custom class.
5. Storage dùng `TreeMap`/`DynArray`, **KHÔNG** `dict`/`list`.
6. Class chính phải tên đúng `Contract` và `extends gl.Contract`.
7. **Mọi** `gl.nondet.*` phải nằm trong `gl.vm.run_nondet_unsafe(leader_fn, validator_fn)`.
8. Chỉ `from genlayer import *`. **KHÔNG** `import genlayer as gl` hay `import genlayer`
   (sẽ ghi đè `gl` mà sandbox inject → `AttributeError`).

Chi tiết + cách debug trong `docs/COMMON_ERRORS.md`.

## 7. Frontend

`frontend/index.html` dùng `genlayer-js` (CDN ESM), gọi thật:
`writeContract` cho các action, `readContract` cho view, `waitForTransactionReceipt`
với `status:"FINALIZED"`. Có loading state khi chờ consensus và hiển thị `reason`
mà AI trả về. Sau khi deploy, điền `CONTRACT_ADDRESS` trong `frontend/src/config.js`.

## 8. Deploy nhanh

- Studio: reset storage → hard refresh → deploy `storage_test.py` trước →
  rồi `rent_arbiter.py` → copy address vào `config.js`.
- CLI: `bash scripts/deploy.sh testnet-asimov`.

## 9. Định hướng khi được yêu cầu mở rộng (milestone)

Ưu tiên các nâng cấp giữ đúng "GenLayer fit" và "contract quality":
- Appeal/dispute flow (stake để kháng nghị, AI re-evaluate vòng 2).
- Reputation cho chủ nhà/người thuê theo lịch sử phán quyết.
- Multi-source: cross-check giá thuê/giá sửa chữa khu vực để định giá hư hỏng.
- Tách multi-contract: Treasury / Reputation / Appeal.
- Mỗi milestone cần: git diff + before/after + CHANGELOG entry + metric cụ thể.

---

**Khi sửa code, luôn tự hỏi: "Việc này có làm validator chỉ còn kiểm hình dạng
thay vì ý nghĩa không? Có phá vỡ 8 ràng buộc GenLayer không? Có làm phần AI/web
trở thành tuỳ chọn thay vì trái tim không?" — nếu có, làm lại.**
