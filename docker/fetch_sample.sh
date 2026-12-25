#!/bin/bash
# Usage: fetch_sample.sh <data folder>
# Downloads and unpacks the authors' sample: object meshes and two labelled logs (5.4 GB).
set -eu
mkdir -p "$1"
cd "$1"
curl -fL -C - -o sample.tar https://labelfusion.csail.mit.edu/data/LabelFusion_Sample_Data.tar
echo "c57c109c0da0a0c7d75b9795676716a1  sample.tar" | md5sum -c -
tar xf sample.tar
rm sample.tar
chmod -R a+rX LabelFusion_Sample_Data
