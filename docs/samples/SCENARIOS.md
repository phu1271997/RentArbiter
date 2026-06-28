# Kịch bản mẫu để demo RentArbiter

Ba kịch bản dựng sẵn, mỗi cái minh hoạ một loại phán quyết khác nhau. Dùng để
quay video demo hoặc seed dữ liệu cho contract không trống.

> Mẹo: tạo các trang bằng chứng đơn giản (một file HTML có mô tả tình trạng +
> ảnh) host trên GitHub Pages / IPFS / bất kỳ URL công khai nào đọc được, rồi
> dán link vào contract. AI sẽ render và đọc nội dung text.

---

## Kịch bản 1 — FULL_REFUND (trả hết cọc cho người thuê)

Hao mòn hoàn toàn bình thường, chủ nhà đòi khấu trừ vô lý.

- **Deposit:** 100000
- **Move-in note:** "Căn hộ sơn mới, sàn gỗ không trầy, bếp sạch sẽ."
- **Move-out note:** "Sơn tường phai nhẹ theo thời gian, một vài lỗ đinh nhỏ chỗ treo tranh, sàn có vết mờ do đi lại bình thường."
- **Deduction claimed:** 30000
- **Phán quyết kỳ vọng:** `tenant_refund ≈ 100000`, `landlord_award ≈ 0`.
  Lý do: tất cả đều là hao mòn tự nhiên, người thuê không chịu trách nhiệm.

---

## Kịch bản 2 — PARTIAL (chia tỷ lệ)

Có cả hao mòn lẫn một hư hỏng thật.

- **Deposit:** 100000
- **Move-in note:** "Thảm phòng khách mới, tường trắng sạch, cửa kính nguyên vẹn."
- **Move-out note:** "Tường có vài vết bẩn nhẹ cần lau (bình thường), nhưng thảm phòng khách bị vết cháy lớn do tàn thuốc và một ô cửa kính bị nứt."
- **Deduction claimed:** 60000
- **Phán quyết kỳ vọng:** `landlord_award` ở mức trung bình (đền thảm cháy + kính nứt), phần còn lại trả người thuê. Ví dụ `tenant_refund ≈ 55000`, `landlord_award ≈ 45000`.
  Lý do: vết bẩn là hao mòn (không tính), nhưng cháy thảm và nứt kính là hư hỏng do người thuê.

---

## Kịch bản 3 — LANDLORD_FAVORED (nghiêng về chủ nhà)

Hư hỏng nghiêm trọng, có chủ đích.

- **Deposit:** 100000
- **Move-in note:** "Toàn bộ thiết bị mới: tủ lạnh, máy giặt, điều hoà hoạt động tốt. Tường nguyên vẹn."
- **Move-out note:** "Tường bị khoan nhiều lỗ lớn không trám, điều hoà bị tháo mất, có mùi và vết bẩn nặng do thú cưng không được phép, nhiều mảng tường bị vẽ bậy."
- **Deduction claimed:** 90000
- **Phán quyết kỳ vọng:** `landlord_award` cao (gần mức đòi), `tenant_refund` thấp. Ví dụ `landlord_award ≈ 85000`, `tenant_refund ≈ 15000`.
  Lý do: phần lớn là hư hỏng do người thuê gây ra vượt xa hao mòn thông thường.

---

## Cách chạy nhanh trên Studio

1. Deploy `rent_arbiter.py`.
2. `open_lease(tenant, movein_url, movein_note)` kèm `value = 100000`.
3. `submit_moveout_evidence(0, moveout_url, moveout_note)`.
4. `open_dispute(0, deduction_claimed)`.
5. `adjudicate(0)` → chờ đồng thuận.
6. `get_lease(0)` → đọc verdict + reason.
