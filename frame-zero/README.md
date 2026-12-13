### This is the working directory for the frame.
#The other frame is still around because I am using some of its code on the birdmic, and I have yet to clean everything up. There is a lot of dead code in frame. 

<img width="1880" height="1980" alt="raspberry-pi-gpio-pinout-en" src="https://github.com/user-attachments/assets/aa721c9d-3e9c-4b17-8b83-1eaa996be7e3" />
# AvianVisitors e-ink frame

## Capture after collage updates

After the live site successfully refreshes its recent detections, it asks the
same host to run `frame/shoot.py` when the species, counts, or selected time
window change. The trigger starts the installed `.venv` asynchronously, uses
the current site's origin and time window, and skips duplicate or overlapping
captures. A capture-browser refresh does not trigger another run.

Install the screenshot environment with `frame/install.sh`. The web-server
account must be able to read and execute `frame/.venv` and `frame/shoot.py`.
Direct-LAN requests follow the station's configured admin-auth policy;
forwarded/public requests require the normal station admin authorization.
The completed PNG is published at the Caddy webroot as `/frame.png`, so it is
viewable at `http://birdnet.local/frame.png`. Each capture is staged privately
in the webroot and atomically replaces the previous image when complete. The
capture log remains in the web-server account's temporary
`avian-frame-capture-*` directory as `shoot.log`; launch failures are reported
in the web server's error log.





I am using a pi Zero, and a waveshare 9.7 Inch display with Hat. The device is powered by a pi sugar battery. 
https://github.com/waveshareteam/9.7inch_e-Paper_E


Example script is here:
https://github.com/waveshareteam/9.7inch_e-Paper_E/blob/main/example/RaspberryPi_JetsonNano/python/examples/epd_9in7e_test.py


<img width="4381" height="2295" alt="Untitled" src="https://github.com/user-attachments/assets/304ab6ba-029c-4239-9ab9-23acc6f514da" />
    It looks like this assembled.

<img width="5712" height="4284" alt="Untitled" src="https://github.com/user-attachments/assets/54c82b4f-1ddd-47aa-84ce-521f9da37ac6" />
    The connection between the pi and the display.

### Procedure 
install pi os lite 32 bit, on the frame.

```bash
ssh <your-username>@<ip>
sudo raspi-config
```

Use config to turn sudo password off. 

 Install git and run the installer:
```bash
sudo apt update && sudo apt install -y git
curl -s https://raw.githubusercontent.com/Iden-Bottcher/AvianVisitorsPiZeroWaveshare9.7Inch/refs/heads/avian-visitors/frame-zero/installZero.sh | bash
```

The installer fetches the frame once immediately and then installs a systemd
timer to check for updates at the start of every hour. Each scheduled run
unblocks Wi-Fi, waits 20 seconds for the network, runs `fetchFrame.py`, then
blocks Wi-Fi again. The timer runs as the installing user and uses `sudo rfkill`
to control Wi-Fi; configure passwordless sudo for this unattended operation.
If the OS was down during an hourly check, the persistent timer runs one missed
check when the OS starts again.

The Waveshare display is put into its sleep state after a display attempt.
The Pi itself stays powered on so the timer can run; this setup does not shut
down or suspend the Pi between checks. A fully powered-off Pi needs separate
wake-capable hardware and configuration to run hourly.
