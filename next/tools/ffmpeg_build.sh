#!/bin/bash
# A small FFmpeg for DropConvert: opens the common videos and sounds, makes only what the app offers.
# Needs MSYS2 (UCRT64) with make, diffutils and mingw-w64-ucrt-x86_64- gcc, nasm, pkgconf, libvpx, opus,
# libvorbis, lame, ffnvcodec-headers. Unpack ffmpeg-9.1.tar.xz beside this script and run it there;
# then copy out/ffmpeg.exe to next/ffmpeg/. (about 170 MB of downloads, 5 minutes)
set -e
P=mingw-w64-ucrt-x86_64; pacman -S --noconfirm --needed --cachedir "$(pwd)/dl" $P-dav1d >/dev/null
mkdir -p out && cd out
E() { local k=$1; shift; for x in $(echo "$*"); do printf -- "--enable-$k=%s " $x; done; }
../ffmpeg-9.1/configure --disable-everything --disable-autodetect --disable-doc --disable-network --disable-debug --disable-avdevice \
 --disable-ffplay --disable-ffprobe --enable-static --disable-shared --pkg-config-flags=--static --enable-w32threads \
 --enable-mediafoundation --enable-ffnvcodec --enable-nvenc --enable-libvpx --enable-libopus --enable-libvorbis --enable-libmp3lame --enable-libdav1d \
 --extra-libs="-lmpg123 -lshlwapi" --extra-cflags="-ffunction-sections -fdata-sections" --extra-ldflags="-static -Wl,--gc-sections -s" \
 $(E encoder libvpx_vp9 libopus libvorbis h264_mf h264_nvenc aac libmp3lame flac pcm_s16le wrapped_avframe) \
 $(E muxer mp4 ipod matroska webm ogg opus mp3 flac wav null) \
 $(E decoder h264 hevc vp8 vp9 vp6 vp6f libdav1d mpeg1video mpeg2video mpeg4 msmpeg4v1 msmpeg4v2 msmpeg4v3 mjpeg wmv1 wmv2 wmv3 vc1 theora h263 h263i flv prores dvvideo huffyuv ffv1 rawvideo gif cinepak svq1 svq3 qtrle rv30 rv40 \
   aac aac_latm ac3 eac3 dca truehd mp1 mp2 mp3 opus vorbis flac alac wmav1 wmav2 wmapro wmalossless ape wavpack amrnb amrwb cook adpcm_ima_wav adpcm_ima_qt adpcm_ms \
   pcm_s16le pcm_s16be pcm_s24le pcm_s24be pcm_s32le pcm_s32be pcm_f32le pcm_f64le pcm_u8 pcm_s8 pcm_alaw pcm_mulaw) \
 $(E demuxer mov matroska avi asf ogg mp3 flac wav w64 aac ac3 eac3 dts truehd mpegts mpegps mpegvideo flv amr amrnb amrwb aiff caf ape wv rm dv m4v h264 hevc au gif) \
 --enable-parsers $(E bsf aac_adtstoasc h264_mp4toannexb hevc_mp4toannexb vp9_superframe extract_extradata null) $(E protocol file pipe) \
 $(E filter scale format aformat aresample null anull fps transpose hflip vflip rotate trim atrim setpts asetpts crop pad yadif ssim)
make -j14 ffmpeg.exe
strip ffmpeg.exe; ls -la ffmpeg.exe
