# Ghép lại file imu.bag

Hai file `imu.bag` (2.07 GB) vượt giới hạn 2 GB/file của Git LFS nên được cắt đôi
(`imu.bag.part00`, `imu.bag.part01`) trong:

- `imu_20261205_113959/`
- `imu_20261205_113959_fix/`

Ghép lại (chạy trong từng thư mục):

```bash
cat imu.bag.part00 imu.bag.part01 > imu.bag && sha256sum -c imu.bag.sha256
```

```powershell
cmd /c copy /b imu.bag.part00 + imu.bag.part01 imu.bag
(Get-FileHash imu.bag -Algorithm SHA256).Hash   # so với imu.bag.sha256
```
