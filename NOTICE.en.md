[简体中文](NOTICE.md) | **English**

# Protocol references and licensing

D75Gateway is an independent Python gateway implementation. It references publicly documented or implemented wire formats from the following projects:

- MMDVM / MMDVMHost: https://github.com/g4klx/MMDVMHost
- ircDDBGateway (ConnectData, HeaderData, AMBEData, PollData, DPlusHandler): https://github.com/g4klx/ircDDBGateway/tree/master/Common
- DroidStar (REF protocol): https://github.com/nostar/DroidStar
- XLXd (DCS / DExtra server implementations): https://github.com/LX3JL/xlxd
- D75Link (behavioral documentation): https://github.com/jflozanor/d75link

The protocol references are intended as wire-format references. No complete copyright, patent or source-provenance audit has been performed. No third-party source, radio captures, D75Link executable or codec binary is intentionally bundled in the source distribution. Starting with v0.8.1 the maintainer-supplied voice and host defaults are intentionally included. No license to redistribute external assets is implied.

No project-wide license has been selected. Public repository access does not by itself grant permission to reuse, modify or redistribute the project beyond applicable law and platform terms. Before adopting a project license or distributing the code, review source provenance, license compatibility, AMBE patent considerations where relevant, and TTS audio distribution terms. TTS tools and codecs are external optional development tools and are not included.

The optional Windows build embeds the CPython runtime and uses PyInstaller. These have their own licensing and redistribution obligations. Review the applicable CPython license and notices, PyInstaller license and bootloader distribution exception, and bundled libraries before distributing a compiled executable. No additional permission to redistribute third-party AMBE voice data is implied.

## Default resource provenance (v0.8.1)

The maintainer supplied `audio.zip` and `hosts.zip` and requested their inclusion in this repository. The four AMBE/INDX voice pairs and the three active host tables and three upstream reference tables are preserved verbatim under `d75gateway/resources/defaults/`. No lock, previous backup or refresh-state file is included. The earlier English voice banks were obtained from an ircDDBGateway/Pi-Star installation; the Mandarin banks were generated using the Edge TTS / xombe workflow. The supplied refresh metadata identifies the Pi-Star HTTPS host-list endpoint. See `docs/resources.md` for counts and known limitations. No independent asset license or permission grant was supplied. The inclusion request is not evidence of permission to redistribute third-party assets; review the relevant copyright, TTS terms, codec and host-list redistribution terms before making this archive or a binary containing its assets publicly available.

## Windows launcher dependencies (v0.8.2)

The Windows executable uses Python Tkinter with Tcl/Tk, and bundles pystray and Pillow for optional tray support. The build collects available dependency license files, including six where installed. Review the generated notices and applicable redistribution terms before distribution. No new mandatory third-party package is required by the gateway core.

## Android Preview build dependencies

The Android project uses Kotlin, Android Gradle Plugin, Chaquopy 17.2 and embedded CPython 3.13. See [Chaquopy](https://chaquo.com/chaquopy/) and [its source and licensing](https://github.com/chaquo/chaquopy). Review runtime and dependency notices and bundled asset redistribution rights before publishing any debug or release APK.
