#!/bin/bash
set -ex
#This script is to setup the AADB tool
cd SVF-16.0.0
git clone https://github.com/SVF-tools/SVF.git
cd SVF
git checkout 5c9d6b5a
git apply ../SVF-mychanges.patch
source build.sh
echo "SVF build complete"


cd ../..

git clone https://github.com/riscv-collab/riscv-gnu-toolchain.git
mkdir -p riscv_toolchain_install_dir
cd riscv-gnu-toolchain
git submodule update --init --recursive
mkdir build
cd build
../configure --prefix=/artifact/riscv_toolchain_install_dir --with-arch=rv64gv_zvl512b_zicsr --with-abi=lp64d
make
echo "RISC-V GNU Toolchain build complete"

cd ../
cd llvm-project
mkdir build
cd build
cmake -G Ninja ../llvm -DLLVM_ENABLE_PROJECTS="clang" -DLLVM_TARGETS_TO_BUILD="Native;RISCV" -DCMAKE_BUILD_TYPE=Debug -DLLVM_ENABLE_LLD=ON
make -j$(nproc)
echo "LLVM build complete"

