@echo off
REM Script to create a real NTFS VHD on Windows using native diskpart.exe.
REM Run from an Administrator Command Prompt.
set VHD_PATH=%~dp0disk_images\real_ntfs.vhd
echo Creating 32MB NTFS VHD at %VHD_PATH% ...
(
  echo create vdisk file="%VHD_PATH%" maximum=32
  echo select vdisk file="%VHD_PATH%"
  echo attach vdisk
  echo create partition primary
  echo format fs=ntfs quick label="RealNTFS"
  echo detach vdisk
) > "%TEMP%\diskpart_script.txt"
diskpart /s "%TEMP%\diskpart_script.txt"
del "%TEMP%\diskpart_script.txt"
echo VHD creation completed.

