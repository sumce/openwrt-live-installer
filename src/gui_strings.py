"""Desktop translations. Keys are stable; diagnostics from Linux are retained verbatim."""
LANGUAGES={"zh":"简体中文","en":"English","ja":"日本語","ko":"한국어"}
# key | English | Simplified Chinese | Japanese | Korean
_ROWS="""network|Network|网络配置|ネットワーク|네트워크
settings|OpenWrt setup|OpenWrt 配置|OpenWrt 設定|OpenWrt 설정
settings_intro|Optional first-boot LAN settings for the installed OpenWrt, separate from the Live network.|可选：配置安装后 OpenWrt 首次启动的 LAN 网络，与 Live 安装环境的网络独立。|インストール後の OpenWrt の初回 LAN 設定です。Live 環境とは別です。|설치된 OpenWrt의 최초 부팅 LAN 설정입니다. Live 네트워크와 별개입니다.
settings_unavailable|Prepare an official verified image to enable these settings. Local restore is unchanged.|准备官方已校验镜像后可配置；本地还原不修改。|検証済みの公式イメージが必要です。ローカル復元は変更しません。|검증된 공식 이미지가 필요합니다. 로컬 복원은 변경하지 않습니다.
settings_default|Keep firmware defaults|保留固件默认配置|ファームウェアの初期設定を維持|펌웨어 기본값 유지
settings_custom|Customize LAN settings|自定义 LAN 网络|LAN 設定を変更|LAN 설정 지정
lan_address|LAN IPv4 address|LAN 管理 IP|LAN IPv4 アドレス|LAN IPv4 주소
lan_gateway|LAN upstream gateway (optional)|LAN 上级网关（可选）|LAN 上位ゲートウェイ (省略可)|LAN 상위 게이트웨이 (선택)
lan_dhcp|LAN DHCPv4 server|LAN DHCPv4 服务|LAN DHCPv4 サーバー|LAN DHCPv4 서버
dhcp_on|Enable|启用|有効|활성화
dhcp_off|Disable|关闭|無効|비활성화
settings_hint|WAN and IPv6 defaults are unchanged. Do not enable DHCPv4 on a LAN that already has a DHCP server. Leave gateway blank for a normal WAN router; IPv6 RA/DHCPv6 may still run.|WAN 和 IPv6 保留固件默认配置。已有 DHCP 服务器的局域网，请关闭此设备的 DHCPv4 服务。普通 WAN 路由模式请留空上级网关；IPv6 RA/DHCPv6 仍可能启用。|WAN と IPv6 は初期設定のままです。既存の DHCP サーバーがある LAN では DHCPv4 を無効にしてください。通常の WAN ルーターでは上位ゲートウェイを空欄にします。|WAN 및 IPv6 기본값은 유지됩니다. 기존 DHCP 서버가 있는 LAN에서는 DHCPv4를 끄세요. 일반 WAN 라우터는 상위 게이트웨이를 비워 두세요.
settings_access|After first boot, use this LAN address (web UI depends on the installed firmware).|首次启动后使用以下 LAN 地址（网页管理界面取决于所安装的固件）。|初回起動後は以下の LAN アドレスを使用します (Web UI はファームウェアによります)。|첫 부팅 후 다음 LAN 주소를 사용하세요 (웹 UI는 설치된 펌웨어에 따라 다릅니다).
source|System image|系统镜像|システムイメージ|시스템 이미지
disk|Installation target|安装目标|インストール先|설치 대상
finish|Finish|完成|完了|완료
language|Language|语言|言語|언어
ready|Ready|就绪|準備完了|준비 완료
working|Working…|处理中…|処理中…|처리 중…
success|Completed|操作完成|完了|완료
error|Operation failed|操作失败|処理に失敗しました|작업 실패
cancel|Cancel download|取消下载|ダウンロードを中止|다운로드 취소
cancelled|Download cancelled|下载已取消|ダウンロードを中止しました|다운로드 취소됨
terminal|Return to terminal|返回终端|端末に戻る|터미널로 돌아가기
reboot|Restart|重启|再起動|재시작
reboot_confirm|Remove the installation media before restarting. Restart now?|请先移除安装介质，确定重启？|インストールメディアを取り外して再起動しますか？|설치 미디어를 제거한 후 재시작할까요?
busy|Wait for the current operation to finish.|请等待当前操作完成。|処理が完了するまでお待ちください。|현재 작업이 완료될 때까지 기다리세요.
net_intro|Configure a wired connection for downloading images, or skip for offline installation.|配置有线网络以下载镜像；离线安装可跳过。|ダウンロード用の有線接続を設定します。オフラインの場合は省略できます。|이미지 다운로드용 유선 연결을 설정하세요. 오프라인 설치는 건너뛸 수 있습니다.
interface|Ethernet interface|有线网卡|有線インターフェース|유선 인터페이스
method|Connection method|连接方式|接続方式|연결 방식
manual|Manual IPv4|手动 IPv4|手動 IPv4|수동 IPv4
address|IPv4 address|IPv4 地址|IPv4 アドレス|IPv4 주소
mask|Subnet mask / prefix|子网掩码 / 前缀|サブネットマスク / プレフィックス|서브넷 마스크 / 접두사
mask_hint|Example: 24 or 255.255.255.0. An address with /prefix takes precedence.|例如 24 或 255.255.255.0；IP 自带 /前缀时优先使用。|例: 24 または 255.255.255.0。IP の /プレフィックスを優先します。|예: 24 또는 255.255.255.0. IP에 포함된 /접두사가 우선합니다.
gateway|Default gateway|默认网关|デフォルトゲートウェイ|기본 게이트웨이
dns|DNS servers|DNS 服务器|DNS サーバー|DNS 서버
optional|Optional|可选|省略可|선택 사항
scan|Rescan|重新扫描|再スキャン|다시 검색
apply|Apply network|应用网络|ネットワークを適用|네트워크 적용
test|Test Internet|测试联网|接続テスト|인터넷 테스트
status|Network status|网络状态|ネットワーク状態|네트워크 상태
reachable|Official HTTPS server reachable|官方 HTTPS 服务器连接成功|公式 HTTPS サーバーに接続できました|공식 HTTPS 서버 연결 성공
next|Continue|继续|次へ|계속
back|Back|返回|戻る|뒤로
online|Official download|官方下载|公式ダウンロード|공식 다운로드
offline|Offline / restore|离线安装 / 恢复|オフライン / 復元|오프라인 / 복원
source_intro|Choose an official x86-64 image or a complete local disk image.|选择官方 x86-64 镜像或本地完整磁盘镜像。|公式 x86-64 またはローカルのディスクイメージを選択します。|공식 x86-64 또는 로컬 전체 디스크 이미지를 선택하세요.
version|Release / snapshot|发行版 / 快照版|リリース / スナップショット|릴리스 / 스냅샷
load_versions|Load versions|获取版本|バージョンを取得|버전 가져오기
image|System image|系统镜像|システムイメージ|시스템 이미지
refresh|Refresh images|刷新镜像|イメージを更新|이미지 새로고침
mirror|Download source|下载加速源|ダウンロード元|다운로드 소스
speedtest|Test sources|测速|速度テスト|속도 테스트
sample|Sample speed (KiB/s); actual speed and mirror freshness may vary.|小样本测速（KiB/s）；实际速度和镜像同步状态可能不同。|サンプル速度 (KiB/s)。実速度と同期状態は変動します。|샘플 속도(KiB/s). 실제 속도와 동기화 상태는 달라질 수 있습니다.
unavailable|Unavailable|不可用|利用不可|사용 불가
verify_note|Official HTTPS SHA-256 metadata is always used, including mirror downloads.|所有下载源均使用官方 HTTPS 获取的 SHA-256 校验值。|ミラーでも公式 HTTPS の SHA-256 を使って検証します。|미러에서도 공식 HTTPS의 SHA-256으로 검증합니다.
fs_note|SquashFS: read-only system + factory reset. Ext4: writable root filesystem.|SquashFS：只读系统层，支持恢复出厂；Ext4：可读写根文件系统。|SquashFS: 読み取り専用システムと初期化。Ext4: 書き込み可能。|SquashFS: 읽기 전용 시스템과 초기화. Ext4: 쓰기 가능한 루트.
download|Download and verify|下载并校验|ダウンロードして検証|다운로드 및 검증
select_image|Load versions and select an image first.|请先获取版本并选择镜像。|先にイメージを選択してください。|먼저 버전과 이미지를 선택하세요.
boot_mismatch|The image boot mode differs from the current firmware. Continue?|镜像引导方式与当前固件不一致，继续？|起動方式が異なります。続行しますか？|이미지 부팅 방식이 현재 펌웨어와 다릅니다. 계속할까요?
snapshot_warn|Snapshots are development builds and may not include LuCI. Continue?|快照版为开发构建，可能没有 LuCI。继续？|開発版には LuCI がない場合があります。続行しますか？|개발 빌드에는 LuCI가 없을 수 있습니다. 계속할까요?
partition|Local image partition|本地镜像分区|ローカルイメージのパーティション|로컬 이미지 파티션
mount|Mount read-only|只读挂载|読み取り専用でマウント|읽기 전용 마운트
file|Disk image file|磁盘镜像文件|ディスクイメージファイル|디스크 이미지 파일
browse|Browse…|浏览…|参照…|찾아보기…
sha|Trusted SHA-256 (optional)|可信 SHA-256（可选）|信頼できる SHA-256 (任意)|신뢰할 수 있는 SHA-256 (선택)
local_warn|Only complete .img / .img.gz disk images. Restoration overwrites the entire target disk.|仅支持完整 .img / .img.gz。恢复会覆盖整个目标磁盘。|完全な .img / .img.gz のみ。復元はディスク全体を上書きします。|전체 .img / .img.gz만 지원합니다. 복원은 대상 디스크 전체를 덮어씁니다.
trust|No trusted checksum was provided. Trust this local image?|未提供可信校验值，确定信任此本地镜像？|チェックサムがありません。このイメージを信頼しますか？|신뢰할 수 있는 체크섬이 없습니다. 이 이미지를 신뢰할까요?
prepare|Prepare local image|准备离线镜像|ローカルイメージを準備|로컬 이미지 준비
target_intro|Choose the entire disk. The installer never writes until you explicitly confirm.|选择整块目标磁盘。只有明确确认后才会写入。|ディスク全体を選択します。確認するまで書き込みません。|전체 대상 디스크를 선택하세요. 명시적으로 확인하기 전에는 쓰지 않습니다.
no_image|No image is prepared. Continue from System image first.|尚未准备镜像，请先完成系统镜像步骤。|先にシステムイメージを準備してください。|먼저 시스템 이미지를 준비하세요.
prepared|Prepared; no disk has been written.|镜像已准备，尚未写入磁盘。|準備完了。ディスクには未書き込みです。|준비 완료. 디스크에 쓰지 않았습니다.
verified|SHA-256 verified|SHA-256 已校验|SHA-256 検証済み|SHA-256 검증됨
unverified|Local, not independently verified|本地镜像未独立校验|ローカル・未検証|로컬 이미지 미검증
target|Target disk|目标磁盘|対象ディスク|대상 디스크
disk_scan|Detected disks|已检测磁盘|検出されたディスク|감지된 디스크
eligible|Eligible|可安装|インストール可能|설치 가능
protected|Protected|受保护|保護対象|보호됨
no_disks|No disks detected.|未检测到磁盘。|ディスクが検出されませんでした。|디스크가 감지되지 않았습니다.
capacity|Root partition size (GiB)|根分区容量（GiB）|ルートパーティション容量 (GiB)|루트 파티션 용량(GiB)
original|Keep image default|保持镜像默认|イメージの既定値|이미지 기본값 유지
custom_size|Custom capacity|自定义容量|容量を指定|사용자 지정 용량
fill_disk|Use all available space|使用全部可用空间|利用可能な全領域|사용 가능한 전체 공간
custom_gib|Custom root size (GiB)|自定义根分区（GiB）|指定容量 (GiB)|사용자 지정 루트 크기 (GiB)
capacity_hint|Root capacity is limited only by target geometry and Ext4 format. Expansion does not resize the boot partition.|容量由目标磁盘、分区表和 Ext4 格式决定，扩容不改变引导分区大小。|容量はディスクとパーティション形式、Ext4 によって決まります。起動領域のサイズは変更しません。|용량은 디스크, 파티션 형식 및 Ext4에 따라 결정됩니다. 부팅 영역 크기는 유지됩니다.
capacity_local|SquashFS recovery and local restore preserve the original layout.|SquashFS 恢复型镜像和本地还原保留原始分区布局。|SquashFS とローカル復元は元のレイアウトを保持します。|SquashFS 및 로컬 복원은 기존 레이아웃을 유지합니다.
sq_hint|SquashFS stays read-only. OpenWrt initializes the writable overlay on first boot.|SquashFS 仍为只读，OpenWrt 首次启动时初始化可写 overlay。|SquashFS は読み取り専用のままです。初回起動時に overlay を初期化します。|SquashFS는 읽기 전용이며 첫 부팅에서 쓰기 가능한 overlay를 초기화합니다.
erase_warn|All data on the selected disk will be lost. Mounted, USB, read-only and active disks are protected.|所选磁盘的全部数据都会丢失。已挂载、USB、只读及使用中的磁盘受保护。|対象ディスクの全データが失われます。使用中、USB、読み取り専用ディスクは保護されます。|선택 디스크의 모든 데이터가 삭제됩니다. 마운트, USB, 읽기 전용 및 사용 중인 디스크는 보호됩니다.
select_disk|Select a target disk explicitly.|请明确选择目标磁盘。|対象ディスクを選択してください。|대상 디스크를 선택하세요.
disk_small|The selected size exceeds target disk capacity.|所选容量超过目标磁盘空间。|ディスクの容量を超えています。|선택 용량이 대상 디스크보다 큽니다.
confirm|Confirm whole-disk erasure|确认覆盖整盘|ディスク全体の消去を確認|전체 디스크 삭제 확인
type_token|Enter this exact text to confirm:|请输入以下完整文字确认：|確認のため次の文字を正確に入力してください:|확인하려면 다음 문구를 정확히 입력하세요:
install|Install and verify|安装并读回校验|インストールと検証|설치 및 검증
complete|Installation and readback verification completed.|安装成功，读回校验通过。|インストールと読み戻し検証が完了しました。|설치 및 읽기 검증이 완료되었습니다.
remove|Remove the ISO or USB installer, then restart into OpenWrt.|移除 ISO 或安装 U 盘，然后重启进入 OpenWrt。|ISO または USB を取り外し、OpenWrt を起動してください。|ISO 또는 설치 USB를 제거한 후 OpenWrt로 재시작하세요.
download_phase|Downloading / copying|下载 / 复制镜像|ダウンロード / コピー|다운로드 / 복사
decompress_phase|Decompressing|解压镜像|展開中|압축 해제
write_phase|Writing disk|写入磁盘|ディスク書き込み|디스크 쓰기
verify_phase|Verifying disk|读回校验|ディスク検証|디스크 검증
expand_phase|Preparing expanded partition|准备扩容分区|パーティションを拡張|파티션 확장 준비
check_phase|Checking expanded image|校验扩容镜像|拡張イメージを検証|확장 이미지 검증
"""
_TABLE={}
for row in _ROWS.strip().splitlines():
    key,en,zh,ja,ko=row.split("|")
    _TABLE[key]={"en":en,"zh":zh,"ja":ja,"ko":ko}

def tr(language,key):
    return _TABLE[key][language]
