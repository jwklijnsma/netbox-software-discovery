#!/bin/sh
# Make the plugin scripts executable; DirectAdmin runs them directly.
D=/usr/local/directadmin/plugins/netbox_discovery
chmod 755 "$D"/admin/index.html "$D"/reseller/index.html "$D"/user/index.html
chmod 644 "$D"/lib/*.py
exit 0
