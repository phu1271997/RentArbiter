# Kiến trúc RentArbiter

## Tổng quan

RentArbiter là một Intelligent Contract đơn lẻ quản lý vòng đời tranh chấp cọc thuê nhà, cộng một frontend tĩnh gọi vào nó qua `genlayer-js`. Toàn bộ phán quyết xảy ra **on-chain** thông qua bồi thẩm đoàn AI của GenLayer.

## Mô hình dữ liệu

```
Contract
├── leases: TreeMap[u256, Lease]   # mọi hợp đồng thuê theo id
├── next_id: u256                  # bộ đếm id tự tăng
└── owner: Address                 # người deploy

Lease
├── landlord, tenant: Address
├── deposit: u256                  # tiền cọc khoá trong escrow
├── status: str                    # OPEN | MOVEOUT | DISPUTED | RESOLVED | CLOSED
├── deduction_claimed: u256        # chủ nhà đòi khấu trừ bao nhiêu
├── movein_evidence: DynArray[Evidence]
├── moveout_evidence: DynArray[Evidence]
├── verdict_tenant_refund: u256    # kết quả: trả người thuê
├── verdict_landlord_award: u256   # kết quả: giao chủ nhà
├── verdict_reason: str            # giải thích của AI
├── withdrawable_tenant: u256      # pull-payment
└── withdrawable_landlord: u256

Evidence
├── url: str                       # link web công khai
├── note: str                      # mô tả ngắn
└── submitted_by: Address
```

## State machine

```
            open_lease (payable)
                  │
                  ▼
              ┌───────┐  add_movein_evidence (loop)
              │ OPEN  │◀─────────────────────────┐
              └───┬───┘                          │
                  │ submit_moveout_evidence       │
                  ▼                               │
            ┌──────────┐ submit_moveout_evidence ─┘
            │ MOVEOUT  │
            └────┬─────┘
                 │ open_dispute(deduction_claimed)
                 ▼
            ┌──────────┐
            │ DISPUTED │
            └────┬─────┘
                 │ adjudicate()  ← AI Jury
                 ▼
            ┌──────────┐ withdraw (tenant) + withdraw (landlord)
            │ RESOLVED │────────────────────────────────┐
            └──────────┘                                 ▼
                                                    ┌────────┐
                                                    │ CLOSED │
                                                    └────────┘
```

## Luồng đồng thuận của `adjudicate()`

Đây là phần lõi, là nơi GenLayer tạo ra giá trị không thể sao chép.

### Leader function
1. Trích bằng chứng từ storage **ra biến cục bộ** (block nondet không đọc được storage).
2. `gl.nondet.web.render(url, mode="text")` từng link move-in rồi move-out; bắt lỗi link chết thành chuỗi `[UNREACHABLE]`.
3. Dựng prompt nêu rõ **nguyên tắc phân xử**: phân biệt hao mòn tự nhiên (người thuê không chịu trách nhiệm) với hư hỏng do người thuê (chịu trách nhiệm), và quy tắc giải quyết mơ hồ **nghiêng về trả cọc cho người thuê**.
4. `gl.nondet.exec_prompt(..., response_format="json")` trả về JSON: `landlord_award`, `tenant_refund`, `verdict`, `reason`.

### Validator function — kiểm Ý NGHĨA, không kiểm hình dạng
1. Kiểm `gl.vm.Return` hợp lệ + parse JSON.
2. Ép **bất biến số học**: tổng = deposit, không âm, không vượt `deduction_claimed`.
3. Chạy lại LLM của validator để **tự ước lượng** mức khấu trừ hợp lý.
4. Chỉ đồng thuận nếu:
   - hai bên **cùng nghiêng về một phía** (ai được lợi giống nhau), **và**
   - con số lệch **≤ 15% tiền cọc** (trừ vùng ~50/50 thì chỉ cần trong dung sai).

Thiết kế này khiến hai validator có thể diễn đạt phán quyết khác nhau nhưng vẫn đồng thuận nếu **kết luận thực chất trùng nhau** — và từ chối những phán quyết "đúng định dạng nhưng sai bản chất".

## Xử lý edge-case

| Tình huống | Xử lý |
|---|---|
| Link bằng chứng chết | `[UNREACHABLE]` đưa vào prompt, AI được dặn nghiêng về trả cọc người thuê |
| LLM trả JSON hỏng | `validator_fn` từ chối → mạng không đồng thuận sai |
| Tiền cọc = 0 | `open_lease` raise lỗi |
| Khấu trừ > cọc | `open_dispute` raise lỗi |
| Người ngoài can thiệp | mọi method kiểm `sender ∈ {landlord, tenant}` |
| Phán quyết không bảo toàn cọc | `adjudicate` ép lại bất biến trước khi ghi sổ |
| Re-entrancy / send thất bại | dùng **pull-payment** (`withdraw`), không đẩy tiền trực tiếp |

## Hướng mở rộng (milestone tương lai)

- **Multi-contract**: tách Treasury / Reputation / Appeal thành các contract phối hợp.
- **Appeal flow**: stake để kháng nghị, AI re-evaluate vòng hai.
- **Reputation**: chấm điểm chủ nhà/người thuê theo lịch sử phán quyết.
- **Multi-source**: cross-check với dữ liệu giá thuê khu vực để định giá hư hỏng.
