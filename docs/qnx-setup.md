# Prepare the QNX replay guest

The runner targets Ubuntu 24.04 or WSL2, QNX SDP 8.0 for Linux, QEMU 8.2.2 x86_64 with TCG, and the standard QNX image generated for QEMU. It needs no KVM, USB passthrough, physical peripherals, cloud connection or elevated Linux privileges.

## 1. Prepare a private image

If you already have a stopped guest built with your SSH public key, skip image creation. Use your trusted build directory as `image` and the matching private key path as `key` in step 2.

For a new guest, use a **fresh directory outside the checkout**. [mkqnximage](https://www.qnx.com/developers/docs/8.0/com.qnx.doc.neutrino.utilities/topic/m/mkqnximage.html) can replace an existing image and its data. Run these commands in the same Bash session from the repository root. Adjust the location of the SDP environment script for your installation.

```bash
source "$HOME/qnx800/qnxsdp-env.sh"
umask 077
image=$(mktemp -d "$HOME/safecell-image.XXXXXXXX")
key="$image/replay_client"
ssh-keygen -q -t ed25519 -N '' -f "$key"
(
  cd "$image" &&
  mkqnximage --type=qemu --arch=x86_64 --ssh-ident="$key.pub" --build
)
```

Keep this dedicated, non-interactive key private. Use it only with this isolated test guest. The QNX image builder creates a separate host identity. The client public key allows login. The host public key lets the runner authenticate the VM.

## 2. Copy the powered-off image and pin its host identity

The commands below assume a trusted, freshly generated host key in the build directory. For an existing guest, verify its identity from your trusted local build records first. Never replace a mismatched record with an unverified key from the network.

```bash
private=$(mktemp -d "$HOME/safecell-run.XXXXXXXX")
cp "$image"/output/{ifs.bin,disk-qemu,disk-qemu.vmdk} "$private/"
hostkey="$image/local/misc_files/ssh_host_ed25519_key.pub"
ssh-keygen -lf "$hostkey"
awk 'NR == 1 {print "[127.0.0.1]:2222", $1, $2}' "$hostkey" > "$private/known_hosts"

export SC_VM_IMAGE_DIR="$private"
export SC_VM_KNOWN_HOSTS="$private/known_hosts"
export SC_VM_KEY="$key"
export SC_VM_PORT=2222
```

To persist these paths, place a JSON object in the ignored file `local/guest.json` with the same variable names as keys and the expanded local paths as values. Environment variables take precedence. Never include key material. The default port is 2222. If it is occupied, choose another unprivileged port and use the same port in the trusted record.

## 3. Run and recheck

```bash
make check-env
make test-host
make build-qnx
make demo-qnx
make verify-replay
```

The preflight checks for readable assets, a private client key, a trusted entry for the selected port and an available loopback address. The SSH handshake verifies the actual host key during the boot. The runner checks the target OS and architecture before transferring anything.

QEMU runs with `-accel tcg -cpu max,-avx2`, a snapshot disk, two virtual CPUs, 1 GiB RAM, restricted user networking and an SSH forward bound to loopback. The guest run uses a unique directory under `/tmp`. The runner owns its QEMU child and stops it on success or failure. Writes to the snapshot are discarded on exit.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Missing qcc | Source your SDP environment in the current shell and check your local license |
| Busy port | Choose a free port and update the matching host record. Leave existing processes alone |
| SSH fingerprint or login failure | Verify the image, its generated host key and the client identity used at build time |
| Boot timeout | Check the ignored `build/console.log` and `build/qemu.log` locally |
| Stale evidence | Run `make demo-qnx` again after changing the binary, source or inputs |

The setup requires a guest that supports root login by the dedicated SSH key and legacy SCP. The scripts use strict SSH verification and never rebuild an image, change SSH configuration or install software.
