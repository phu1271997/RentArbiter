# Changelog

Theo [Semantic Versioning](https://semver.org/).

## [1.0.0] — Bản phát hành đầu

### Added
- Intelligent Contract `rent_arbiter.py`: vòng đời tranh chấp cọc thuê nhà đầy đủ (OPEN → MOVEOUT → DISPUTED → RESOLVED → CLOSED).
- AI Jury qua `gl.vm.run_nondet_unsafe`: đọc bằng chứng web on-chain, phân biệt hao mòn tự nhiên với hư hỏng do người thuê.
- `validator_fn` kiểm tra **ý nghĩa** phán quyết (đồng thuận theo kết luận + dung sai 15%), không chỉ kiểm schema.
- Pull-payment (`withdraw`) chống re-entrancy và send thất bại.
- Frontend single-file gọi thật qua `genlayer-js`: 4 bước trọn luồng người dùng, loading state khi chờ consensus, hiển thị lý do AI.
- Bộ test `tests/test_rent_arbiter.py`: happy path + edge cases + bất biến bảo toàn cọc.
- `contracts/storage_test.py`: contract sanity deploy trước.
- Tài liệu: README, ARCHITECTURE.md, COMMON_ERRORS.md, 3 kịch bản demo.

### Security
- Ép bất biến số học `landlord_award + tenant_refund == deposit` ở cả validator lẫn sau đồng thuận.
- Kiểm tra phân quyền trên mọi method ghi.
- TreeMap safe read (kiểm tồn tại trước khi truy cập).
