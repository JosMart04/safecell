# Third-party requirements

SafeCell H1 contains the team's C sources, Python and shell tooling, test data and documentation. It vendors no dependencies, model weights, device drivers, QNX files or prebuilt executables.

| External requirement | Use | Terms |
| --- | --- | --- |
| [GCC](https://gcc.gnu.org/onlinedocs/gcc/Copying.html) | Host C compiler | GNU GPL with applicable runtime exceptions |
| [GNU Make](https://www.gnu.org/software/make/), [Bash](https://www.gnu.org/software/bash/), [GNU Coreutils](https://www.gnu.org/software/coreutils/) and standard Linux command-line utilities | Build and verification | Respective open-source licenses |
| [Python](https://docs.python.org/3/license.html) | Standard library only | PSF License and included notices |
| [QEMU](https://www.qemu.org/docs/master/about/license.html) | Isolated x86_64 guest | GPL version 2 and component-specific terms |
| [OpenSSH](https://www.openssh.com/policy.html) | Guest identity and file transfer | BSD-style and component-specific terms |
| [QNX SDP 8.0 and QNX OS 8.0](https://www.qnx.com/download/feature.html?programid=51624) | Target toolchain and runtime | Separate QNX license required |

The tested host used Ubuntu 24.04 on Windows with WSL2. Windows and QNX remain subject to their own terms. Each evaluator supplies their own licensed target environment. The [MIT license](LICENSE) applies to the team's original SafeCell work.
