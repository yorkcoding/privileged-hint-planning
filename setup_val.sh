#!/bin/bash
# Builds VAL's Validate binary into ./VAL/build/bin/Validate
git clone --depth 1 https://github.com/KCL-Planning/VAL.git
cd VAL && mkdir -p build && cd build
cmake .. -DCMAKE_BUILD_TYPE=Release
make -j4 Validate
