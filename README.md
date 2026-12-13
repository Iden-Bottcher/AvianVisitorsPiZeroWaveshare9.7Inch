# A Fork of AvianVisitors for the Pi Zero and Waveshare 9.7" E-Ink E6 Display
The OG: https://github.com/Twarner491/AvianVisitors

I bought the wrong pi for the display, so I am trying to get it to work. The required pi for the frame is a Zero 2 W, I have a Pi Zero. The Zero is 32 bit, so some of the image generation will have to be migrated to run on the other Pi, and the code for the frame will be remade from scratch. This would not work with birdweather, or any other source of bird data, only with a paired bird mic. 

I bought a waveshare display, because the Inky Impressions display was sold out on amazon. This will require a different driver from the original AvianVisitors. 

# We do these things not because they are easy, but because we thought they would be easy. 

## Why this fork exists

This is an experimental adaptation of the AvianVisitors frame for a Raspberry Pi Zero and a Waveshare 9.7-inch E-Ink E6 display. 
The Pi Zero is a 32 bit device. To make this work, the image generation software from the original frame will be moved to the bird mic, and therefore it will require a bird mic on the same network. The OG frame could run as a standalone device, pulling info from other sources such as BirdWeather. This one REQUIRES a paired bird mic. 

The general flow for the OG:
On the bird mic :   Raw audio -> BirdNET identifies birds by bird song -> AvianVisitors makes a local website with a collage and a statistics. 
On the frame :      Every hour it visits a server (could be the local bird mic) for bird statistics. -> generates a collage for the frame as a static image -> displays the image.

The general flow for this fork: 
On the bird mic :   Raw audio -> BirdNET identifies birds by bird song -> AvianVisitors makes a local website with a collage and a statistics -> visits its own server with chromium, and generates a static image from the collage-> puts static image on its server.
On the frame :      Every hour it visits local server for static image ->  displays the image.


## Work in progress

This project is under active development and is not yet workable. 

Current status:

  **Bird mic**
- **Hardware:** Pi 4b-3G with a 32 GB drive. Same as the OG.
- **Software:** Same as the OG. 

  **Bird frame**
- **Hardware:** Pi zero, Pi suger 1200 mAh battery, and Waveshare 9.7-inch E-Ink E6 display.
- **Software:** Needs a lot of work.

## Work

- [x] Make a github account, fork the repo, and start messing around.
- [x] Migrate image generation software to new location.
- [ ] Figure out why the birdmic isn't shouwing up as a name. birdmic.local doesn't work.
- [ ] Size the image correctly on birdmic.
- [ ] Add a control to rotate the image 90 degrees. 
- [x] Update bird mic installer, to work with new software. 
- [x] Get frame to fetch image over network, confirm the image is new and uncorrupted.
- [x] Get the frame to dither and reformat the image to work with the display.
- [x] Get the display drivers working.
- [ ] Get the frame to auto update every 30 minuets.
- [x] Make an installation procedure and script for frame.
- [ ] Figure out how to fit all this janky hardware into a neat package for a Christmas gift.


## Procedure
install pi os 64 bit, on the birdmic os.

```bash
ssh <your-username>@<ip>
sudo raspi-config
```

Use config to turn sudo password off. 


```bash
curl -s https://raw.githubusercontent.com/Iden-Bottcher/AvianVisitorsPiZeroWaveshare9.7Inch/refs/heads/avian-visitors/newinstaller.sh | bash
```

After installation is successful, use raspi-config again, Performance Options → Overlay File System
Turn overlay file system on, and enable boot protection. Reboot. This will make the filesystem read-only, with temporary files deleted on reboot. What this means in practice is that the pi will function normally, but will be more robust to powerless. Whenever it reboots, it will reset to exactly where it was when overlay was turned on. Everything else will be lost. Logs, recordings, etc will be lost. However, the chance of corruption furring an unexpected power loss is minimal. 
