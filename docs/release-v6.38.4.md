**Install**

```bash
sudo apt update
sudo apt install ./adminpanel_6.38.4_all.deb
sudo adminpanel-selfcheck
```

Your accounts, certificate, port and settings are kept. Full guide: [docs/INSTALL.md](https://github.com/kofas3690/AdminPanel/blob/main/docs/INSTALL.md).

### No more drop for everyone when a device is added or removed
Adding, removing or changing a VPN device or server used to recreate the whole WireGuard interface. Every other connected device, including yours, lost its session and took about 15 seconds to reconnect by itself.

Now, when only the list of devices and servers changes, the interface stays up and gets its new peers in place (`wg syncconf`). Everyone else keeps their connection. A removed device is still cut off at once, because its peer and keys are gone from the running interface in the same step. The interface is only recreated when its own settings change (its private key or its port). The automatic undo works the same way.

Tested with real WireGuard tunnels: while one device kept sending, another was removed and a third added. Before, the busy device lost the hub for 15.3 seconds. Now it never lost it, the removed device was locked out immediately, and the new one connected straight away.

This applies to the advanced editor's interfaces too.
