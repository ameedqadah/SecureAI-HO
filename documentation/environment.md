# Phase 1 environment

Ubuntu 24.04.5 LTS on WSL 2 reported x86_64, Git 2.43.0, Python 3.12.3, 12 logical CPUs and 7.6 GiB RAM. The initial inventory did not find CMake, Ninja, or g++. Use up to six build jobs on this host and reduce the job count if memory becomes constrained.

## System packages

In Ubuntu Bash, after approval for system changes:

```bash
sudo apt-get update
sudo apt-get install -y git python3 g++-13 cmake ninja-build libc6-dev libssl-dev time
dpkg-query -W g++-13 cmake ninja-build libc6-dev git python3
```

Expected result: APT exits successfully and dpkg prints each installed package revision. The first build uses the required NR dependencies. SQLite and Eigen are optional for this baseline.

Observed package revisions on the development host:

| Package | Revision |
|---|---|
| g++-13 | `13.3.0-6ubuntu2~24.04.1` |
| CMake | `3.28.3-1build7` |
| Ninja | `1.11.1-2` |
| libc6-dev | `2.39-0ubuntu8.12` |
| Git | `1:2.43.0-1ubuntu7.3` |
| Python | `3.12.3-0ubuntu2.1` |

## Source revisions and smoke tests

In Ubuntu Bash, place upstream sources on the Linux filesystem. Run the bootstrap from an interactive Bash session and stop if any command fails. The initial checkout resolved both source revisions. The commands below reuse those revisions in a fresh installation.

```bash
mkdir -p ~/secureai-ho-toolchain
cd ~/secureai-ho-toolchain
git clone --depth 1 --branch ns-3.49 https://gitlab.com/nsnam/ns-3-dev.git ns-3.49
cd ns-3.49
git clone --depth 1 --branch 5g-lena-v5.2.y https://gitlab.com/cttc-lena/nr.git contrib/nr
git -C contrib/nr fetch --depth 1 origin 1205eefe82a7d66400ac6aafddef2f94a42dcd15
git -C contrib/nr checkout --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = 418210e8914e9f6bcb5cddbcc94a2cecb7853b68
test "$(git -C contrib/nr rev-parse HEAD)" = 1205eefe82a7d66400ac6aafddef2f94a42dcd15
CXX=g++-13 ./ns3 configure --enable-modules=nr --enable-examples --enable-tests
./ns3 build -j 6
./ns3 run cttc-nr-demo
python3 test.py --no-build --suite=nr-x2-handover
python3 test.py --no-build --suite=nr-x2-handover-measures
```

Expected result: configuration includes the NR module, the demo exits successfully with traffic statistics, and both handover suites report PASS. Record exact revisions and observed results after the run.

## Verification on the development host

| Check | Observed result |
|---|---|
| CMake configure | NR, examples and tests enabled |
| Build | Completed with GCC 13.3.0 and Ninja |
| `cttc-nr-demo` | Exited successfully. Two UDP flows received 5,998 and 5,990 packets out of 6,000 sent per flow |
| `nr-x2-handover` | PASS |
| `nr-x2-handover-measures` | PASS |

CMake reported that optional Eigen and SQLite features were unavailable. The demo and both handover suites ran with this configuration. The packet counts are environment smoke-test observations from the upstream demo.

[5G-LENA installation](https://cttc-lena.gitlab.io/nr/html/) · [ns-3 Linux prerequisites](https://www2.nsnam.org/docs/installation/html/linux.html) · [ns-3.49 CMake requirements](https://gitlab.com/nsnam/ns-3-dev/-/raw/ns-3.49/CMakeLists.txt) · [NR test suites](https://cttc-lena.gitlab.io/nr/html/group__test.html)
