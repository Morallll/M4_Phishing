CREATE TABLE IF NOT EXISTS samples (
 ma TEXT PRIMARY KEY, loai TEXT NOT NULL CHECK(loai IN ('email','url')),
 tieu_de TEXT NOT NULL DEFAULT '', noi_dung TEXT NOT NULL DEFAULT '',url TEXT NOT NULL DEFAULT '',
 nhan TEXT NOT NULL CHECK(nhan IN ('lua_dao','thuong','khong_chac')),
 nguoi_gan TEXT NOT NULL CHECK(length(trim(nguoi_gan))>0),nguon TEXT NOT NULL DEFAULT '',
 ma_khuon_mau TEXT NOT NULL DEFAULT '',ma_nhom TEXT NOT NULL DEFAULT '',ngay_gan TEXT NOT NULL DEFAULT '',
 created_at TEXT NOT NULL, filter_policy_version TEXT NOT NULL,
 CHECK((loai='email' AND length(trim(noi_dung))>0 AND url='') OR (loai='url' AND length(trim(url))>0 AND noi_dung='' AND tieu_de=''))
);