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
cd riscv-gnu-toolchain
git submodule update --init --recursive
mkdir build
cd build
../configure
make
echo "RISC-V GNU Toolchain build complete"

cd ../
cd llvm-project
mkdir build
cd build
cmake -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release -DLLVM_ENABLE_PROJECTS="clang;lld" -DLLVM_TARGETS_TO_BUILD="RISCV" ../
make -j$(nproc)
echo "LLVM build complete"

