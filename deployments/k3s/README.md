# 单节点 K3s 安装

入口为 [scripts/install-k3s.sh](../../scripts/install-k3s.sh)，面向使用 systemd 的 Linux amd64 推理节点。支持从 Annex 内网制品库、离线目录或上游下载指定版本的安装器、K3s 和镜像包。运行前请确认节点可用空间充足。

## 内网安装

安装脚本的固定下载地址为 `https://minio.lingmind.cn:8443/annex/inference/install-k3s.sh`。发布时将脚本和下方三个依赖文件放在同一目录。

也可以从 Annex 仓库根目录执行。首次安装需要 root 或 sudo 权限。内网模式只访问脚本中指定的 MinIO，禁止重定向。每个制品均按脚本内置的 SHA-256 校验。

```bash
bash scripts/install-k3s.sh check
sudo bash scripts/install-k3s.sh
```

`check` 下载并校验三个制品，退出时清除临时文件。安装时会再次下载。需要直接访问上游时显式选择 `online` 模式。

## 离线安装

把脚本和以下三个匹配版本的文件复制到同一目录。脚本中固定的版本是 `v1.37.4+k3s1`。

- `k3s-upstream.sh`
- `k3s`
- `k3s-airgap-images-amd64.tar.zst`

```bash
bash install-k3s.sh check-offline
sudo bash install-k3s.sh offline
```

安装模式检测到已有本机 K3s 配置和可执行文件时只做就绪检查。发现其他已有集群标记或不完整的安装时会退出。新装时关闭 Traefik 和 ServiceLB，kubeconfig 权限为 0600。脚本检查节点就绪、CoreDNS 和 local-path-provisioner 部署状态及 local-path 存储类，之后可单独运行推理服务安装器。

## 验证脚本

在仓库根目录运行 `bash deployments/k3s/test.sh`。提供制品目录作为第一个参数，可额外验证离线包。测试只走帮助、参数检查和校验模式，不更改集群。
