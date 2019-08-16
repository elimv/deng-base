#!/bin/bash

# cleanup resources directories
rm -rf resources/var

# copy config files
mkdir -p resources/var/src/sonder-deng/conf/dev
mkdir -p resources/var/src/sonder-deng/conf/prod
cp -rp ../conf/dev/* resources/var/src/sonder-deng/conf/dev/
cp -rp ../conf/prod/* resources/var/src/sonder-deng/conf/prod/

# copy soure code
mkdir -p resources/var/src/sonder-deng/lib
mkdir -p resources/var/src/sonder-deng/dev
cp -rp ../lib/* resources/var/src/sonder-deng/lib/
cp -rp ../dev/* resources/var/src/sonder-deng/dev/


# create exec.sh file
echo '#!/bin/bash
set -e
exec "$@"' > resources/exec.sh
chmod +x resources/exec.sh

