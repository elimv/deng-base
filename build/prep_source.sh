#!/bin/bash

# cleanup resources directories
rm -rf resources/var

# copy env file
# cp /var/src/sonder-deng/.bash_profile resources/

# copy config files
mkdir -p resources/var/src/sonder-deng/conf/dev
mkdir -p resources/var/src/sonder-deng/conf/prod
cp -rp /var/src/sonder-deng/conf/dev/* resources/var/src/sonder-deng/conf/dev/
cp -rp /var/src/sonder-deng/conf/prod/* resources/var/src/sonder-deng/conf/prod/

# copy encrypted passwords
# mkdir -p resources/etc/sonder
# rsync -av --progress /etc/sonder resources/etc/

# create dummy keys files (will be copied over once built at server)
# touch resources/etc/sonder/id_rsa 
# touch resources/etc/sonder/id_rsa.pub 

# copy soure code
mkdir -p resources/var/src/sonder-deng
rsync -av --progress /var/src/sonder-deng/.ssh resources/var/src/sonder-deng/ 
rsync -av --progress /var/src/sonder-deng/lib resources/var/src/sonder-deng/ 
rsync -av --progress /var/src/sonder-deng/src resources/var/src/sonder-deng/ --exclude resources --exclude *.img*

# create exec.sh file
echo '#!/bin/bash
set -e
exec "$@"' > resources/exec.sh
chmod +x resources/exec.sh

