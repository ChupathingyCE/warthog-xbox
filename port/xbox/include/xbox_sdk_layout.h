/*
XBOX_SDK_LAYOUT.H

The layouts of the SDK structures the game's units hand the console's
libraries, checked when the build compiles. The game's units are compiled
against the January SDK's declarations (the game's port/include/xdk), the
platform units and the libraries against the later SDK's. A structure the
two see differently is passed wrong without a word, so each one here has
its size and every field's offset written down, and two units check them:
src/xbox_sdk_layout.c with the later SDK's headers, game/xbox_sdk_layout.c
with the game's. A header change that moves a field, even one that keeps
the size, stops the build.

The numbers are the ones both sides have today. The structures the two SDKs
lay out differently are converted between them in the platform layer and
checked side by side below (XBOX_SDK_LAYOUT_GAME):
- XNADDR: 12 bytes in the game, 36 in the library (src/xbox_winsock_hooks.c).
- DSBUFFERDESC and DSSTREAMDESC: the same size, but the January mix bin mask
  is a list of bins in the later library (src/xbox_dsound.c).
Direct3D's are left out: its library is the August 2001 build, not the
later SDK's, so the later SDK's headers are no measure of it.

Built with i386's alignment (the console's), so the numbers are only right
there.
*/

#ifndef __XBOX_SDK_LAYOUT_H
#define __XBOX_SDK_LAYOUT_H

#define XBOX_SDK_SIZE(type, size) \
	_Static_assert(sizeof(type) == (size), "the size of " #type " moved")
#define XBOX_SDK_OFFSET(type, field, offset) \
	_Static_assert(__builtin_offsetof(type, field) == (offset), #type "." #field " moved")

/* ---------- input (XInputGetState, XInputSetState, XInitDevices) */

XBOX_SDK_SIZE(struct _XINPUT_GAMEPAD, 18);
XBOX_SDK_OFFSET(struct _XINPUT_GAMEPAD, wButtons, 0);
XBOX_SDK_OFFSET(struct _XINPUT_GAMEPAD, bAnalogButtons, 2);
XBOX_SDK_OFFSET(struct _XINPUT_GAMEPAD, sThumbLX, 10);
XBOX_SDK_OFFSET(struct _XINPUT_GAMEPAD, sThumbLY, 12);
XBOX_SDK_OFFSET(struct _XINPUT_GAMEPAD, sThumbRX, 14);
XBOX_SDK_OFFSET(struct _XINPUT_GAMEPAD, sThumbRY, 16);

XBOX_SDK_SIZE(struct _XINPUT_STATE, 22);
XBOX_SDK_OFFSET(struct _XINPUT_STATE, dwPacketNumber, 0);
XBOX_SDK_OFFSET(struct _XINPUT_STATE, Gamepad, 4);

XBOX_SDK_SIZE(struct _XINPUT_RUMBLE, 4);
XBOX_SDK_OFFSET(struct _XINPUT_RUMBLE, wLeftMotorSpeed, 0);
XBOX_SDK_OFFSET(struct _XINPUT_RUMBLE, wRightMotorSpeed, 2);

XBOX_SDK_SIZE(struct _XINPUT_FEEDBACK_HEADER, 66);
XBOX_SDK_OFFSET(struct _XINPUT_FEEDBACK_HEADER, dwStatus, 0);
XBOX_SDK_OFFSET(struct _XINPUT_FEEDBACK_HEADER, hEvent, 4);
XBOX_SDK_OFFSET(struct _XINPUT_FEEDBACK_HEADER, Reserved, 8);

XBOX_SDK_SIZE(struct _XINPUT_FEEDBACK, 70);
XBOX_SDK_OFFSET(struct _XINPUT_FEEDBACK, Header, 0);
XBOX_SDK_OFFSET(struct _XINPUT_FEEDBACK, Rumble, 66);

XBOX_SDK_SIZE(struct _XDEVICE_PREALLOC_TYPE, 8);
XBOX_SDK_OFFSET(struct _XDEVICE_PREALLOC_TYPE, DeviceType, 0);
XBOX_SDK_OFFSET(struct _XDEVICE_PREALLOC_TYPE, dwPreallocCount, 4);

XBOX_SDK_SIZE(struct _XPP_DEVICE_TYPE, 12);

/* ---------- sound (DirectSound) */

XBOX_SDK_SIZE(struct tWAVEFORMATEX, 18);
XBOX_SDK_OFFSET(struct tWAVEFORMATEX, wFormatTag, 0);
XBOX_SDK_OFFSET(struct tWAVEFORMATEX, nChannels, 2);
XBOX_SDK_OFFSET(struct tWAVEFORMATEX, nSamplesPerSec, 4);
XBOX_SDK_OFFSET(struct tWAVEFORMATEX, nAvgBytesPerSec, 8);
XBOX_SDK_OFFSET(struct tWAVEFORMATEX, nBlockAlign, 12);
XBOX_SDK_OFFSET(struct tWAVEFORMATEX, wBitsPerSample, 14);
XBOX_SDK_OFFSET(struct tWAVEFORMATEX, cbSize, 16);

XBOX_SDK_SIZE(struct xbox_adpcmwaveformat_tag, 20);
XBOX_SDK_OFFSET(struct xbox_adpcmwaveformat_tag, wfx, 0);
XBOX_SDK_OFFSET(struct xbox_adpcmwaveformat_tag, wSamplesPerBlock, 18);

XBOX_SDK_SIZE(struct _DSBUFFERDESC, 24);
XBOX_SDK_OFFSET(struct _DSBUFFERDESC, dwSize, 0);
XBOX_SDK_OFFSET(struct _DSBUFFERDESC, dwFlags, 4);
XBOX_SDK_OFFSET(struct _DSBUFFERDESC, dwBufferBytes, 8);
XBOX_SDK_OFFSET(struct _DSBUFFERDESC, lpwfxFormat, 12);
#ifdef XBOX_SDK_LAYOUT_GAME
XBOX_SDK_OFFSET(struct _DSBUFFERDESC, dwMixBinMask, 16);
XBOX_SDK_OFFSET(struct _DSBUFFERDESC, dwInputMixBinMask, 20);
#else
XBOX_SDK_OFFSET(struct _DSBUFFERDESC, lpMixBins, 16);
XBOX_SDK_OFFSET(struct _DSBUFFERDESC, dwInputMixBin, 20);
#endif

XBOX_SDK_SIZE(struct _DSSTREAMDESC, 24);
XBOX_SDK_OFFSET(struct _DSSTREAMDESC, dwFlags, 0);
XBOX_SDK_OFFSET(struct _DSSTREAMDESC, dwMaxAttachedPackets, 4);
XBOX_SDK_OFFSET(struct _DSSTREAMDESC, lpwfxFormat, 8);
XBOX_SDK_OFFSET(struct _DSSTREAMDESC, lpfnCallback, 12);
XBOX_SDK_OFFSET(struct _DSSTREAMDESC, lpvContext, 16);
#ifdef XBOX_SDK_LAYOUT_GAME
XBOX_SDK_OFFSET(struct _DSSTREAMDESC, dwMixBinMask, 20);
#else
XBOX_SDK_OFFSET(struct _DSSTREAMDESC, lpMixBins, 20);
#endif

XBOX_SDK_SIZE(struct _XMEDIAPACKET, 24);
XBOX_SDK_OFFSET(struct _XMEDIAPACKET, pvBuffer, 0);
XBOX_SDK_OFFSET(struct _XMEDIAPACKET, dwMaxSize, 4);
XBOX_SDK_OFFSET(struct _XMEDIAPACKET, pdwCompletedSize, 8);
XBOX_SDK_OFFSET(struct _XMEDIAPACKET, pdwStatus, 12);
XBOX_SDK_OFFSET(struct _XMEDIAPACKET, hCompletionEvent, 16);
XBOX_SDK_OFFSET(struct _XMEDIAPACKET, pContext, 16);
XBOX_SDK_OFFSET(struct _XMEDIAPACKET, prtTimestamp, 20);

XBOX_SDK_SIZE(struct _XMEDIAINFO, 16);
XBOX_SDK_OFFSET(struct _XMEDIAINFO, dwFlags, 0);
XBOX_SDK_OFFSET(struct _XMEDIAINFO, dwInputSize, 4);
XBOX_SDK_OFFSET(struct _XMEDIAINFO, dwOutputSize, 8);
XBOX_SDK_OFFSET(struct _XMEDIAINFO, dwMaxLookahead, 12);

XBOX_SDK_SIZE(struct _DSCAPS, 16);
XBOX_SDK_OFFSET(struct _DSCAPS, dwFree2DBuffers, 0);
XBOX_SDK_OFFSET(struct _DSCAPS, dwFree3DBuffers, 4);
XBOX_SDK_OFFSET(struct _DSCAPS, dwFreeBufferSGEs, 8);
XBOX_SDK_OFFSET(struct _DSCAPS, dwMemoryAllocated, 12);

XBOX_SDK_SIZE(struct _DSEFFECTIMAGELOC, 8);
XBOX_SDK_OFFSET(struct _DSEFFECTIMAGELOC, dwI3DL2ReverbIndex, 0);
XBOX_SDK_OFFSET(struct _DSEFFECTIMAGELOC, dwCrosstalkIndex, 4);

XBOX_SDK_SIZE(struct _DSI3DL2OBSTRUCTION, 8);
XBOX_SDK_OFFSET(struct _DSI3DL2OBSTRUCTION, lHFLevel, 0);
XBOX_SDK_OFFSET(struct _DSI3DL2OBSTRUCTION, flLFRatio, 4);

XBOX_SDK_SIZE(struct _DSI3DL2OCCLUSION, 8);
XBOX_SDK_OFFSET(struct _DSI3DL2OCCLUSION, lHFLevel, 0);
XBOX_SDK_OFFSET(struct _DSI3DL2OCCLUSION, flLFRatio, 4);

XBOX_SDK_SIZE(struct _DSI3DL2BUFFER, 36);
XBOX_SDK_OFFSET(struct _DSI3DL2BUFFER, lDirect, 0);
XBOX_SDK_OFFSET(struct _DSI3DL2BUFFER, lDirectHF, 4);
XBOX_SDK_OFFSET(struct _DSI3DL2BUFFER, lRoom, 8);
XBOX_SDK_OFFSET(struct _DSI3DL2BUFFER, lRoomHF, 12);
XBOX_SDK_OFFSET(struct _DSI3DL2BUFFER, flRoomRolloffFactor, 16);
XBOX_SDK_OFFSET(struct _DSI3DL2BUFFER, Obstruction, 20);
XBOX_SDK_OFFSET(struct _DSI3DL2BUFFER, Occlusion, 28);

XBOX_SDK_SIZE(struct _DSI3DL2LISTENER, 48);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, lRoom, 0);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, lRoomHF, 4);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, flRoomRolloffFactor, 8);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, flDecayTime, 12);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, flDecayHFRatio, 16);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, lReflections, 20);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, flReflectionsDelay, 24);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, lReverb, 28);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, flReverbDelay, 32);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, flDiffusion, 36);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, flDensity, 40);
XBOX_SDK_OFFSET(struct _DSI3DL2LISTENER, flHFReference, 44);

/* ---------- network (Winsock and XNet) */

XBOX_SDK_SIZE(struct WSAData, 400);
XBOX_SDK_OFFSET(struct WSAData, wVersion, 0);
XBOX_SDK_OFFSET(struct WSAData, wHighVersion, 2);
XBOX_SDK_OFFSET(struct WSAData, szDescription, 4);
XBOX_SDK_OFFSET(struct WSAData, szSystemStatus, 261);
XBOX_SDK_OFFSET(struct WSAData, iMaxSockets, 390);
XBOX_SDK_OFFSET(struct WSAData, iMaxUdpDg, 392);
XBOX_SDK_OFFSET(struct WSAData, lpVendorInfo, 396);

XBOX_SDK_SIZE(struct fd_set, 260);
XBOX_SDK_OFFSET(struct fd_set, fd_count, 0);
XBOX_SDK_OFFSET(struct fd_set, fd_array, 4);

XBOX_SDK_SIZE(struct in_addr, 4);
XBOX_SDK_OFFSET(struct in_addr, S_un, 0);

XBOX_SDK_SIZE(struct sockaddr, 16);
XBOX_SDK_OFFSET(struct sockaddr, sa_family, 0);
XBOX_SDK_OFFSET(struct sockaddr, sa_data, 2);

XBOX_SDK_SIZE(struct sockaddr_in, 16);
XBOX_SDK_OFFSET(struct sockaddr_in, sin_family, 0);
XBOX_SDK_OFFSET(struct sockaddr_in, sin_port, 2);
XBOX_SDK_OFFSET(struct sockaddr_in, sin_addr, 4);
XBOX_SDK_OFFSET(struct sockaddr_in, sin_zero, 8);

XBOX_SDK_SIZE(struct timeval, 8);
XBOX_SDK_OFFSET(struct timeval, tv_sec, 0);
XBOX_SDK_OFFSET(struct timeval, tv_usec, 4);

XBOX_SDK_SIZE(XNKID, 8);
XBOX_SDK_OFFSET(XNKID, ab, 0);

XBOX_SDK_SIZE(XNKEY, 16);
XBOX_SDK_OFFSET(XNKEY, ab, 0);

/* (the game's has the later SDK's last byte too: HALO_XBOX_CONSOLE in the
game's xdk_pdb.h) */
XBOX_SDK_SIZE(XNetStartupParams, 12);
XBOX_SDK_OFFSET(XNetStartupParams, cfgSizeOfStruct, 0);
XBOX_SDK_OFFSET(XNetStartupParams, cfgFlags, 1);
XBOX_SDK_OFFSET(XNetStartupParams, cfgPrivatePoolSizeInPages, 2);
XBOX_SDK_OFFSET(XNetStartupParams, cfgEnetReceiveQueueLength, 3);
XBOX_SDK_OFFSET(XNetStartupParams, cfgIpFragMaxSimultaneous, 4);
XBOX_SDK_OFFSET(XNetStartupParams, cfgIpFragMaxPacketDiv256, 5);
XBOX_SDK_OFFSET(XNetStartupParams, cfgSockMaxSockets, 6);
XBOX_SDK_OFFSET(XNetStartupParams, cfgSockDefaultRecvBufsizeInK, 7);
XBOX_SDK_OFFSET(XNetStartupParams, cfgSockDefaultSendBufsizeInK, 8);
XBOX_SDK_OFFSET(XNetStartupParams, cfgKeyRegMax, 9);
XBOX_SDK_OFFSET(XNetStartupParams, cfgSecRegMax, 10);
XBOX_SDK_OFFSET(XNetStartupParams, cfgQosDataLimitDiv4, 11);

/* (converted: src/xbox_winsock_hooks.c) */
#ifdef XBOX_SDK_LAYOUT_GAME
XBOX_SDK_SIZE(XNADDR, 12);
XBOX_SDK_OFFSET(XNADDR, bSizeOfStruct, 0);
XBOX_SDK_OFFSET(XNADDR, bFlags, 1);
XBOX_SDK_OFFSET(XNADDR, abEnet, 2);
XBOX_SDK_OFFSET(XNADDR, ina, 8);
#else
XBOX_SDK_SIZE(XNADDR, 36);
#endif

/* ---------- system (launch data, saved games, memory) */

XBOX_SDK_SIZE(struct _LAUNCH_DATA, 3072);

XBOX_SDK_SIZE(struct _LD_LAUNCH_DASHBOARD, 3072);
XBOX_SDK_OFFSET(struct _LD_LAUNCH_DASHBOARD, dwReason, 0);
XBOX_SDK_OFFSET(struct _LD_LAUNCH_DASHBOARD, dwContext, 4);
XBOX_SDK_OFFSET(struct _LD_LAUNCH_DASHBOARD, dwParameter1, 8);
XBOX_SDK_OFFSET(struct _LD_LAUNCH_DASHBOARD, dwParameter2, 12);
XBOX_SDK_OFFSET(struct _LD_LAUNCH_DASHBOARD, Reserved, 16);

XBOX_SDK_SIZE(struct _WIN32_FIND_DATAA, 320);

XBOX_SDK_SIZE(struct _XGAME_FIND_DATA, 836);
XBOX_SDK_OFFSET(struct _XGAME_FIND_DATA, wfd, 0);
XBOX_SDK_OFFSET(struct _XGAME_FIND_DATA, szSaveGameDirectory, 320);
XBOX_SDK_OFFSET(struct _XGAME_FIND_DATA, szSaveGameName, 580);

XBOX_SDK_SIZE(struct _MEMORYSTATUS, 32);

#endif
