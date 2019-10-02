#!/bin/bash

# cleanup resources directories
rm -rf resources/var

# copy config files
mkdir -p resources/var/src/deng-base/conf/dev
mkdir -p resources/var/src/deng-base/conf/prod
cp -rp ../conf/dev/* resources/var/src/deng-base/conf/dev/
cp -rp ../conf/prod/* resources/var/src/deng-base/conf/prod/

# copy soure code
mkdir -p resources/var/src/deng-base/lib
mkdir -p resources/var/src/deng-base/dev
cp -rp ../lib/* resources/var/src/deng-base/lib/
cp -rp ../dev/* resources/var/src/deng-base/dev/


# create exec.sh file
echo '#!/bin/bash
set -e
exec "$@"' > resources/exec.sh
chmod +x resources/exec.sh

