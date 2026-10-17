"""Build the editable, beginner-facing GLYPH VOICE workshop presentation.

Run from the repository root:
  .tools/slides-venv/bin/python presentations/build_presentation.py
Requires python-pptx==1.0.2 (separate from the application's dependencies).
All diagrams are native PowerPoint shapes, not flattened screenshots.
"""
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR, MSO_AUTO_SIZE
from pptx.util import Inches, Pt
from pptx.oxml.xmlchemy import OxmlElement

OUT = Path(__file__).resolve().parent
PPT = OUT / 'GLYPH_Voice_Beginners_Workshop.pptx'
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.3333), Inches(7.5)
prs.core_properties.title = 'PCB CUPID GLYPH VOICE — Beginner Workshop'
prs.core_properties.subject = 'From microcontrollers and microphones to your first local voice transcript'
prs.core_properties.author = 'PCB Cupid'
prs.core_properties.keywords = 'Glyph C6, beginner, workshop, Android, web, local speech, transport-r11'

C = dict(bg='F5F7F3', ink='17372D', muted='52685E', mint='C4EF9B', teal='286953',
         line='D7E1D8', white='FFFFFF', dark='112A23', dim='BAD0C4', pale='E5EDE4',
         amber='FFE4AA', amberink='63490F', blue='D7E9F1', coral='F4D9CF')
FONT, MONO = 'Calibri', 'Consolas'
REPO = 'https://github.com/pcbcupid/Glyph-Voice'
FLASH = 'https://espressif.github.io/esptool-js/'
SERIAL = 'https://googlechromelabs.github.io/serial-terminal/'


def color(value):
    return RGBColor.from_string(C.get(value, value))


def shape(s, x, y, w, h, fill='white', kind=MSO_SHAPE.ROUNDED_RECTANGLE, line=None):
    obj = s.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    obj.fill.solid(); obj.fill.fore_color.rgb = color(fill)
    if line:
        obj.line.color.rgb = color(line); obj.line.width = Pt(1)
    else:
        obj.line.fill.background()
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        obj.adjustments[0] = 0.08
    obj._element.spPr.append(OxmlElement('a:effectLst'))  # No inherited theme shadow.
    return obj


def text(s, value, x, y, w, h, size=22, tone='ink', bold=False, align=PP_ALIGN.LEFT,
         font=FONT, link=None):
    obj = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = obj.text_frame
    tf.clear(); tf.word_wrap = True; tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = Inches(0.01)
    tf.margin_top = tf.margin_bottom = Inches(0.015)
    tf.vertical_anchor = MSO_ANCHOR.TOP
    for i, line in enumerate(value.split('\n')):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; p.space_after = Pt(3); p.line_spacing = 1.05
        r = p.add_run(); r.text = line
        r.font.name = font; r.font.size = Pt(size); r.font.bold = bold; r.font.color.rgb = color(tone)
        if link:
            r.font.underline = True
    if link:
        # Shape-level links keep intentional high-contrast text colours in both
        # PowerPoint and LibreOffice, instead of forcing theme-blue link runs.
        obj.click_action.hyperlink.address = link
    return obj


def segment(s, x1, y1, x2, y2, tone='line', width=1.5):
    obj = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    obj.line.color.rgb = color(tone); obj.line.width = Pt(width)
    obj._element.spPr.append(OxmlElement('a:effectLst'))
    return obj


def arrow(s, x, y, w=.42, tone='teal'):
    return shape(s, x, y, w, .28, fill=tone, kind=MSO_SHAPE.RIGHT_ARROW)


def waveform(s, x, y, w=1.2, h=.8, tone='mint'):
    heights = [.26, .64, 1.0, .64, .26]
    for i, v in enumerate(heights):
        shape(s, x + i*w/5, y+(h-h*v)/2, w*.09, h*v, tone)


def chip(s, x, y, scale=1.0, fill='teal'):
    shape(s, x+.3*scale, y+.3*scale, 1.35*scale, 1.35*scale, fill)
    for k in range(4):
        a = .48 + k*.3
        for ax, ay, aw, ah in [(0,a,.3,.08),(1.65,a,.3,.08),(a,0,.08,.3),(a,1.65,.08,.3)]:
            shape(s,x+ax*scale,y+ay*scale,aw*scale,ah*scale,fill,MSO_SHAPE.RECTANGLE)
    text(s,'C6',x+.47*scale,y+.7*scale,1*scale,.5*scale,26*scale,'white',True,PP_ALIGN.CENTER)


def pill(s, value, x, y, w, fill='pale', tone='ink', size=14):
    shape(s,x,y,w,.36,fill)
    text(s,value,x+.09,y+.035,w-.18,.28,size,tone,True,PP_ALIGN.CENTER)


def banner(s, value, y=6.25, fill='pale', tone='ink', size=20):
    shape(s,.65,y,12.03,.61,fill)
    text(s,value,.89,y+.13,11.55,.38,size,tone)


def card(s, x, y, w, h, heading, body='', fill='white', title_size=26, body_size=22, number=None):
    shape(s,x,y,w,h,fill)
    offset = .27
    if number is not None:
        pill(s,str(number),x+.27,y+.26,.5,'ink','white',15)
        offset = .82
    text(s,heading,x+.27,y+offset,w-.54,.68,title_size,'ink',True)
    if body:
        text(s,body,x+.27,y+offset+.72,w-.54,h-offset-.88,body_size,'muted')


def steps(s, items, x=.78, y=2.08, w=11.7, gap=.95):
    for i, (heading, body) in enumerate(items,1):
        yy = y+(i-1)*gap
        pill(s,f'{i:02}',x,yy+.02,.54,'ink','white',15)
        text(s,heading,x+.8,yy,w-.8,.38,23,'ink',True)
        text(s,body,x+.8,yy+.42,w-.8,.53,20,'muted')


def slide(section, title, subtitle=None, notes='', sources=(), dark=False):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid(); s.background.fill.fore_color.rgb = color('dark' if dark else 'bg')
    tone, muted = ('white','dim') if dark else ('ink','muted')
    waveform(s,.65,.34,.4,.24,'mint' if dark else 'teal')
    text(s,'PCB CUPID / GLYPH VOICE',1.13,.32,5,.3,12,tone,True)
    text(s,section.upper(),8.1,.32,4.58,.3,12,muted,False,PP_ALIGN.RIGHT)
    text(s,title,.65,1.02,12.05,1.05,36,tone,True)
    if subtitle:
        text(s,subtitle,.67,1.91,12.0,.58,21,muted)
    segment(s,.65,7.0,12.68,7.0,'teal' if dark else 'line',.7)
    text(s,'BEGINNER WORKSHOP  ·  r11 SETUP',.65,7.12,6,.2,10,muted)
    text(s,f'{len(prs.slides):02}',11.7,7.07,.98,.28,14,muted,True,PP_ALIGN.RIGHT)
    s.notes_slide.notes_text_frame.text = (notes.strip() + '\n\nReference: current GLYPH VOICE source / transport-r11.\n' +
        '\n'.join(REPO+'/blob/main/'+path for path in sources)).strip()
    return s


def flow(s, nodes, y=3.0, x=.7, total=11.95, h=1.72):
    gap=.46; w=(total-gap*(len(nodes)-1))/len(nodes)
    for i,(heading,body) in enumerate(nodes):
        xx=x+i*(w+gap)
        shape(s,xx,y,w,h,'white')
        text(s,heading,xx+.18,y+.3,w-.36,.47,24,'ink',True,PP_ALIGN.CENTER)
        body_y = min(.97, h-.53)
        text(s,body,xx+.16,y+body_y,w-.32,min(.58,h-body_y-.06),19,'muted',False,PP_ALIGN.CENTER)
        if i<len(nodes)-1: arrow(s,xx+w+.055,y+.73,.35)


# 01 — Title / outcome.
s=slide('Make something useful','',dark=True,notes='Audience: first-time makers. Allow about 25–35 minutes for the walkthrough plus hands-on setup. Explain that today is about understanding the parts and using the kit, not writing firmware. Instructor: distribute an r11 merged firmware image and matching current APK/source ZIP; rehearse hardware setup first. The newest setup flow is not claimed to be physically validated by the software checks.',sources=['docs/WORKSHOP.md','docs/TESTING.md'])
pill(s,'A BEGINNER’S BUILD-AND-USE GUIDE',.72,1.38,4.12,'teal','white',13)
text(s,'Your voice.\nMade into text.',.68,2.05,8.3,1.95,58,'white',True)
text(s,'Build a voice transcription kit\nwith PCB Cupid GLYPH C6.',.74,4.4,7.3,1.05,28,'dim')
waveform(s,9.15,2.2,2.75,2.75)
text(s,'Voicing your thoughts',.76,6.16,8,.52,24,'mint',True)

# 02 — A tangible goal before terminology.
s=slide('Start here','What will we make?','Press a button, speak naturally, and read your words.',notes='Demonstrate one short recording if a prepared kit is available. Say that the source of sound is the kit microphone, not the phone microphone. The quotation is illustrative, not a captured measurement.',sources=['kit/README.md','kit/APP.md'])
flow(s,[('Click BOOT','Start recording'),('Speak','The kit hears you'),('Click again','Finish recording'),('Read & copy','Keep your words')],y=2.95)
shape(s,1.9,5.1,9.5,.87,'mint')
text(s,'“Today I built my own voice transcription kit.”',2.12,5.32,9.05,.46,26,'ink',True,PP_ALIGN.CENTER)

# 03 — Microcontroller basics.
s=slide('01 / Understand the parts','What is a microcontroller?','A tiny computer designed to do a specific job.',notes='Use a simple analogy: a full computer can do many things; a microcontroller repeatedly runs a small program to interact with electronics. GPIO means general-purpose input/output: controllable electrical signal pins. No code or processor architecture is needed today. The chip drawing is conceptual.',sources=['kit/HARDWARE.md'])
chip(s,1.03,2.95,1.25)
text(s,'Small computer.\nFocused job.',.9,5.43,3.4,.8,26,'ink',True,PP_ALIGN.CENTER)
card(s,4.65,2.86,7.98,1.03,'Reads inputs','',title_size=26)
text(s,'A button press or mic audio',8.35,3.17,3.95,.52,21,'muted')
card(s,4.65,4.04,7.98,1.03,'Runs instructions','',title_size=26)
text(s,'Code stored on the board',8.35,4.35,3.95,.52,21,'muted')
card(s,4.65,5.22,7.98,1.03,'Controls outputs','',title_size=26)
text(s,'An LED or a Wi-Fi message',8.35,5.53,3.95,.52,21,'muted')

# 04 — The actual board and its controls.
s=slide('01 / Understand the parts','Meet the GLYPH C6','The development board makes the ESP32-C6 chip easier to use.',notes='Hold up a real kit. Point to USB, BOOT, RESET and the status LED on the physical board; do not infer locations from these cards. USB powers the board and provides serial setup. BOOT is GPIO9. The configured LED is GPIO14, active-high in this firmware. A development board includes the chip plus supporting electronics and accessible connections.',sources=['kit/HARDWARE.md','firmware/glyph_voice/config.h'])
card(s,.7,2.92,3.78,3.0,'USB','Power the board.\nInstall its firmware.\nRead setup messages.',number='01')
card(s,4.77,2.92,3.78,3.0,'BOOT button','Click once to start.\nClick again to stop.\nNo need to hold it.',number='02',fill='mint')
card(s,8.84,2.92,3.78,3.0,'Wi-Fi + LED','Wi-Fi carries audio.\nThe LED shows Wi-Fi\nconnection status.',number='03')
banner(s,'The board sends sound. The phone or computer turns that sound into words.')

# 05 — Digital mic, not a speech recognizer.
s=slide('01 / Understand the parts','What does the microphone module do?','It turns changes in sound pressure into digital audio.',notes='Show the supplied T5858-labelled kit module. Explain: air vibrations become a sequence of digital samples. The module does not understand English or generate text. I²S is a wired digital-audio connection between microphone and board, not Wi-Fi or an internet service. The kit module was specified by the user; an exact T5858 module datasheet is not bundled, so confirm power rating with the instructor.',sources=['kit/HARDWARE.md'])
flow(s,[('Your voice','Sound vibrations'),('Mic module','Captures the sound'),('Digital audio','Numbers sent to C6')],y=3.06,h=1.85)
pill(s,'I²S = THE MIC-TO-BOARD AUDIO CONNECTION',2.25,5.3,8.8,'blue','ink',17)
banner(s,'Our supplied kit uses a T5858 microphone module. The microphone does not make the text.')

# 06 — Firmware, STT and UI separation in plain language.
s=slide('01 / Understand the parts','Three jobs, working together','You do not need to write code to use the prepared workshop kit.',notes='Define firmware as the program installed on a microcontroller. Speech-to-text, or STT, means recognising words from audio. Parakeet Unified English is the trained local speech model used here. The model runs on Android or the server computer, never on the C6. It can make mistakes; users should review important text. The app is the part you see and interact with.',sources=['docs/MODEL.md','docs/PROTOCOL.md'])
card(s,.7,2.88,3.78,2.98,'Firmware','The board’s program.\nReads the microphone\nand sends audio.',number='01')
card(s,4.77,2.88,3.78,2.98,'Speech model','Parakeet recognises\nEnglish speech and\nproduces text.',number='02',fill='mint')
card(s,8.84,2.88,3.78,2.98,'App interface','Shows live words,\nkeeps conversations,\nand lets you copy text.',number='03')
banner(s,'Think: capture sound → recognise speech → display text.')

# 07 — Correct Android vs web boundary.
s=slide('01 / Understand the parts','One kit. Two ways to use it.','Choose one path for your workshop session.',notes='Android is native and recognises on the phone. It uses a foreground service for background/locked-screen work, subject to phone power restrictions. Web has a React interface and a Python backend on the participant’s computer. The backend is simply a program running there; it is not automatically a cloud service. iPhone can display the web interface only with the documented computer/LAN setup; Parakeet does not run inside the iPhone browser. Default workshop route is web and server on the same computer.',sources=['kit/APP.md','server/README.md','web/README.md'])
card(s,.7,2.85,5.78,2.85,'Android app','Glyph → phone → text\n\nRecognition runs on your phone.\nThe English model is bundled.',fill='mint',title_size=30)
card(s,6.84,2.85,5.78,2.85,'Web app','Glyph → computer → text\n\nBrowser = the screen you use.\nLocal server = speech processing.',title_size=30)
banner(s,'For web: keep the page visible and computer awake. An iPhone browser still needs the computer.',size=19)

# 08 — Wi-Fi/internet distinction.
s=slide('01 / Understand the parts','Wi-Fi is not the same as the internet','Wi-Fi lets nearby devices talk to each other.',notes='Use the analogy of roads inside a building versus a road to another city. The board and receiver must reach each other on the same trusted local network, with client isolation disabled. A router or phone hotspot can provide that network even without internet. Initial installer/model downloads need internet; optional cloud summaries also need internet. Do not claim the web browser alone runs the model.',sources=['docs/WORKSHOP.md','server/README.md'])
shape(s,.75,2.83,11.83,2.62,'pale')
pill(s,'YOUR LOCAL NETWORK',1.0,3.03,3.3,'teal','white',14)
flow(s,[('Glyph','Sends audio'),('Router / hotspot','Connects the devices'),('Phone / computer','Creates the text')],x=1.03,y=3.66,total=11.27,h=1.35)
text(s,'Local transcription',1.05,5.75,5.0,.48,26,'ink',True)
text(s,'Works without internet after setup.',6.06,5.77,6.15,.56,23,'muted')
text(s,'Downloads and optional cloud summaries are different: those need internet.',1.05,6.41,11.3,.4,18,'muted')

# 09 — Materials, scoped to supported equipment.
s=slide('02 / Build & connect','What you need on the table','Start with the parts. Choose Android or web—not both at once.',notes='USB must support data, not charging only. Use the kit’s compatible digital mic and short wires. Android: Android 8+, 64-bit ARM64, at least 2 GB free storage. Web installers: Windows x64, Linux x86_64 glibc, macOS Intel/Apple Silicon. Plan for 4–6 GB available RAM; actual speed varies. Desktop Chrome/Edge is used for flashing and serial. For Android-only use, the computer is not needed during recording after board setup.',sources=['kit/HARDWARE.md','installation/README.md','kit/APP.md'])
card(s,.7,2.82,5.78,3.12,'Hardware','GLYPH C6 + supplied mic\nShort jumper wires\nUSB data cable\nA trusted 2.4 GHz Wi-Fi network',title_size=28,body_size=23)
card(s,6.84,2.82,5.78,3.12,'Your receiver','Android phone: 2 GB free storage\nOR\nWeb computer: 5 GB free storage\nDesktop Chrome / Edge for setup',title_size=28,body_size=22)
banner(s,'Instructor: provide the current r11 firmware, matching APK and complete web-project ZIP.',size=19)

# 10 — Editable wiring map, not a physical footprint.
s=slide('02 / Build & connect','Wire the mic to the board','Disconnect USB power before adding or moving wires.',notes='These are logical connections, not physical pin locations. Use the supplied board pinout or ask the instructor to identify each pad. GPIO means a controllable signal pin; the number is the GPIO number, not a count of pins from the corner. Connect microphone VCC to 3V3 only if the supplied module supports it. Never apply 5 V to ESP32 signal pins. BOOT and GPIO14 LED are already on the board; no extra wiring is shown. Keep microphone wires short.',sources=['kit/HARDWARE.md','hardware/glyph-voice-wiring.svg'])
shape(s,.8,2.68,3.1,3.22,'ink')
text(s,'GLYPH C6',1.09,2.94,2.5,.5,27,'white',True)
shape(s,9.43,2.68,3.1,3.22,'white')
text(s,'MIC MODULE',9.72,2.94,2.55,.5,26,'ink',True)
rows=[('3V3','VCC*','C47645'),('GND','GND','52685E'),('GPIO16','L/R','876DA3'),('GPIO17','WS','C29A30'),('GPIO22','SCK','317E94'),('GPIO23','SD','39855A')]
for i,(left,right,tone) in enumerate(rows):
    yy=3.63+i*.34
    text(s,left,1.1,yy-.1,2.3,.29,18,'white',True)
    segment(s,3.91,yy+.055,9.42,yy+.055,tone,2.7)
    text(s,right,9.74,yy-.1,2.25,.29,18,'ink',True)
pill(s,'LOGICAL CONNECTIONS — NOT PIN LOCATIONS',3.61,2.99,6.06,'bg','muted',13)
banner(s,'*Use 3V3 only for a 3.3 V-compatible mic module. Never put 5 V on signal pins.',fill='amber',tone='amberink',size=20)

# 11 — Firmware/browser flashing.
s=slide('02 / Build & connect','Install the board’s instructions','Flashing = putting the firmware program onto the board.',notes='Use the instructor’s verified r11 merged image. Actual build filename: glyph_voice.ino.merged.bin. Do not flash the app-only .bin at 0x0. The full image can replace saved Wi-Fi data. Use the exact board/chip ESP32-C6; no Arduino package needed. If auto-connect fails, hold BOOT, tap RESET, release BOOT, then retry. After flashing reset with BOOT released. Desktop browser USB access may require OS serial permissions/drivers. The linked official flasher is a separate tool, not hosted by this project.',sources=['kit/FIRMWARE.md'])
steps(s,[('Open the browser flasher','Desktop Chrome / Edge + USB data cable. No Arduino IDE needed.'),('Connect your board','Select its serial port. Confirm the chip is ESP32-C6.'),('Choose the complete merged firmware','Use glyph_voice.ino.merged.bin at flash address 0x0.'),('Program, then disconnect the flasher','Wait until flashing finishes. Saved Wi-Fi settings may be replaced.')],y=2.55,gap=.83)
text(s,'Open Espressif web flasher ↗',1.56,6.3,6.0,.43,21,'teal',True,link=FLASH)

# 12 — Explain serial before using serial.
s=slide('02 / Build & connect','Talk to your board over USB','A serial terminal shows messages and lets you type replies.',notes='Only one serial program/tab can hold the USB port. Disconnect the flasher first. Its example Console is read-only; the linked Chrome Labs terminal supports input. Settings: 115200, 8 data bits, no parity, 1 stop bit, flow control off. Local echo off avoids displaying passwords. With Flush on enter, a complete line sends on Enter. Firmware accepts CR/LF/CRLF. In naming prompts, answers are not interpreted as commands. Browser terminal requires desktop Chrome/Edge and USB permission.',sources=['kit/FIRMWARE.md'])
card(s,.75,2.84,5.7,2.85,'Use a write-capable terminal','Connect at 115200 baud.\nLocal echo: OFF\nFlush on enter: ON',title_size=27,body_size=24)
shape(s,6.85,2.84,5.7,2.85,'dark')
text(s,'Outside the naming prompts:',7.13,3.12,5.15,.45,22,'dim')
text(s,'HELP        instructions\nSTATUS      current IP\nWIFI SETUP  configure',7.13,3.87,5.13,1.23,20,'mint',False,font=MONO)
text(s,'Open browser Serial Terminal ↗',.86,6.08,7,.46,23,'teal',True,link=SERIAL)
text(s,'Close other monitors first. Only one tab can use the USB port.',.88,6.59,11.6,.34,18,'muted')

# 13 — Startup decision.
s=slide('02 / Build & connect','A three-second choice','Reset or plug in with BOOT released. Watch the countdown.',notes='The configuration window begins when the application starts, after the chip bootloader. Tap BOOT during the three-second firmware countdown to enter setup. With no tap the board uses saved Wi-Fi; a new board enters setup anyway. Holding BOOT across reset instead enters the flashing bootloader. If the monitor opened late, send WIFI SETUP with no app connected; the firmware prints current prompts on USB attachment.',sources=['firmware/glyph_voice/BootSetupWindow.h','kit/FIRMWARE.md'])
for i,n in enumerate(['3','2','1']):
    shape(s,3.53+i*2.2,2.81,1.85,1.12,'mint')
    text(s,n,3.53+i*2.2,2.87,1.85,.98,55,'ink',True,PP_ALIGN.CENTER)
card(s,.78,4.3,5.7,1.66,'Tap BOOT','Start hotspot naming + Wi-Fi setup.',fill='white',title_size=27,body_size=21)
card(s,6.84,4.3,5.7,1.66,'Do nothing','Use the latest saved Wi-Fi.',fill='pale',title_size=27,body_size=21)
text(s,'First-time board? Setup starts automatically. Do not hold BOOT while resetting.',.94,6.48,11.5,.36,19,'muted')

# 14 — Naming, with no sample shared password.
s=slide('02 / Build & connect','Give your board a personal hotspot','These are the board’s setup credentials—not your router’s.',notes='Ask participants to choose labels without spaces, 1–19 ASCII letters, numbers, hyphens or underscores. Password is 8–63 printable ASCII characters and must be retyped for confirmation. Passwords are not echoed; with local echo off there may be no visible characters. Do not suggest reusing the label as a password. The name includes the board hardware suffix to help distinguish duplicate labels. On later setup Enter can keep old values; a forgotten hotspot password can be replaced through USB. Profiles persist separately from router credentials. There is no typing timeout.',sources=['firmware/glyph_voice/HotspotProfile.h','kit/FIRMWARE.md'])
steps(s,[('Choose a label, then Enter','Example: Alice  •  1–19 letters, numbers, - or _'),('Choose a private hotspot password','8–63 characters. Type it twice; it stays hidden. Keep it private.'),('Wait for your hotspot to appear','Your board adds its own suffix. Match the name shown in serial.')],y=2.7,gap=.98)
shape(s,2.0,5.98,9.3,.69,'mint')
text(s,'Example hotspot: GLYPH-Alice-865690',2.23,6.12,8.85,.46,27,'ink',True,PP_ALIGN.CENTER)

# 15 — Make the two networks unmistakable.
s=slide('02 / Build & connect','Two Wi-Fi names. Two different jobs.','First join the board. Then tell it which network to use.',notes='All boards use the setup page IP 192.168.4.1 but each has its own AP. Match the name/suffix with the attached board. Stay connected when warned there is no internet. Enter router or phone hotspot details only in the web form, not in serial. Use WPA2 Personal / 2.4 GHz. Enterprise, web-login and 5 GHz-only networks are not supported. The board tests for up to 30 seconds, saves only on success, then restarts. Rejoin the setup hotspot on failure. When configuring the same phone that will provide the hotspot, enable it immediately after Save; using another device for setup is easier.',sources=['kit/FIRMWARE.md','docs/WORKSHOP.md'])
card(s,.75,2.86,5.7,2.95,'1. Join the board','GLYPH-Alice-865690\nUse your chosen hotspot password.\n\nOpen http://192.168.4.1/',fill='mint',title_size=28,body_size=22)
card(s,6.85,2.86,5.7,2.95,'2. Choose your normal Wi-Fi','Enter router / phone hotspot details.\nUse 2.4 GHz / WPA2.\n\nSelect Save and restart.',title_size=28,body_size=22)
banner(s,'Allow up to 30 seconds. On success, leave BOOT released and rejoin your normal Wi-Fi.',size=20)

# 16 — Address and Wi-Fi status.
s=slide('02 / Build & connect','Find your board’s recording address','An IP address tells the app where your board is on this network.',notes='The shown IP is an example, not a guaranteed board address. Use the actual [ready] line after joining/restarting. Port defaults to 8080 and the app adds /audio. The setup address is usually not the recording address. DHCP can change the IP after restarting a router, so STATUS is useful. GPIO14 is steady when Wi-Fi has an IP; a steady LED does not mean the app connected or the model is loaded. Onboard polarity still needs physical kit verification for the instructor.',sources=['kit/CONNECTION.md','firmware/glyph_voice/StatusLed.h'])
shape(s,.82,2.85,11.67,1.4,'dark')
text(s,'SERIAL OUTPUT — EXAMPLE ONLY',1.12,3.06,9.9,.29,13,'dim',True)
text(s,'[ready] 192.168.1.42:8080',1.12,3.51,10.1,.53,32,'mint',True,font=MONO)
card(s,.82,4.62,5.67,1.12,'LED blinking','',fill='pale',title_size=25)
text(s,'No Wi-Fi IP yet',3.64,4.97,2.5,.46,22,'muted')
card(s,6.82,4.62,5.67,1.12,'LED steady','',fill='mint',title_size=25)
text(s,'Wi-Fi connected',9.37,4.97,2.87,.46,22,'ink')
banner(s,'Copy YOUR board’s IP into Connect Glyph. A steady LED is not the same as model ready.',size=19)

# 17 — Android route.
s=slide('03 / Choose your app','Android: install, connect, get ready','The phone does the speech recognition. The model is already in the APK.',notes='Use a matching current APK supplied by the instructor, not an old Bluetooth build. Allow installation from the trusted browser/file manager when prompted. Android 8+ and ARM64 required; allow 2 GB free storage. Keep the phone on the board’s configured network or host the configured 2.4 GHz phone hotspot. Grant notification/background permissions and review manufacturer battery restrictions. Let the model prepare before BOOT. This is local English STT, not the Android system microphone recognizer.',sources=['kit/APP.md'])
steps(s,[('Install and open GLYPH VOICE','Use the instructor’s current Android APK.'),('Join the board’s configured Wi-Fi','Or enable the phone hotspot that you saved on the board.'),('Connect Glyph → enter the recording IP','Review notification and background/battery prompts.'),('Wait for the model and Connected status','Only then click BOOT. No model download is needed on the phone.')],y=2.55,gap=.84)
banner(s,'Using Android today? You can skip the next two web-install slides.',size=20)

# 18 — Exact copyable installer commands.
s=slide('03 / Choose your app','Web: install once','Extract the entire project ZIP. Open a terminal in that folder.',notes='A terminal is a window where you type a command and press Enter. Windows: open the extracted folder in File Explorer, type cmd in the address bar and press Enter; alternatively double-click installation\\install.cmd. macOS: open Terminal, type cd followed by a space, drag the extracted folder into the terminal, then Enter. Linux: use the folder menu Open in Terminal. Run only the installer line for your OS. Download the current source ZIP and extract it; do not run inside a ZIP viewer. The installers supply project-local Python, Node, dependencies and the verified English model. No Arduino installation is needed. Internet and at least 5 GB free storage are needed during preparation; the model download is about 501 MB. In PowerShell use .\\installation\\install.cmd. Supported CPUs/OSes and troubleshooting are in installation/README.md. Native Windows/macOS workshop rehearsal remains necessary.',sources=['installation/README.md'])
for i,(osname,command) in enumerate([
    ('Windows x64',r'installation\install.cmd'),
    ('Linux x86_64','bash installation/install.sh'),
    ('macOS','bash installation/install-macos.command')]):
    yy=2.82+i*1.02
    shape(s,.82,yy,11.67,.83,'white')
    text(s,osname,1.09,yy+.22,2.57,.41,23,'ink',True)
    text(s,command,3.9,yy+.23,8.2,.45,20,'ink',False,font=MONO)
banner(s,'This installs Python, Node, the web app and the English model. Wait for “Installation complete”.',size=19)

# 19 — Start + authenticate model simply.
s=slide('03 / Choose your app','Web: start, load, connect','Keep the launcher window open. It runs your local speech server.',notes='Windows start-web.cmd; Linux/macOS bash start-web.sh, with start.sh as an alias. Open http://localhost:8765 on the same computer. Connect Glyph → current board IP → Next: speech recognition → Local model. Copy the private server token from the launcher, confirm trusted local audio processing, choose the installed model folder and load it. Model folder: sherpa-onnx-nemo-parakeet-unified-en-0.6b-int8-streaming-1120ms. The token is generated for your local server; it is not a paid cloud API key and changes when server restarts. The picker browses server files. Load includes silence warm-up; wait for Connected before BOOT. An iPhone needs explicit LAN/HTTPS deployment and the computer still running; localhost on the phone points at the phone.',sources=['server/README.md','docs/WORKSHOP.md'])
shape(s,.82,2.67,11.68,.91,'dark')
text(s,'Windows: start-web.cmd    Linux / Mac: bash start-web.sh',1.07,2.95,11.15,.39,20,'mint',False,font=MONO)
steps(s,[('Open http://localhost:8765 on this computer','Connect Glyph → board IP → Next: speech recognition → Local model.'),('Paste the launcher’s private server token','Confirm local processing, choose the installed Parakeet folder, then load it.'),('Wait for loading and Glyph connected','Keep the page visible and computer awake while recording.')],y=3.94,gap=.84)

# 20 — Main everyday interaction, big deliberate visual.
s=slide('04 / Speak & use your words','Click. Speak. Click.','No holding the button. No fixed recording-duration cutoff.',notes='Wait for app/model readiness. First BOOT click begins a recording; second click ends it. The app Stop & summarize action can stop the board too, but recording starts on physical BOOT only. Streaming words appear in chunks and may revise; that is normal model behavior. Short utterances may show only a final result. Stop flushes the final words; allow completion before starting the next recording. No duration timer does not mean unlimited resources or protection from network failures. A new recording becomes a new conversation.',sources=['kit/APP.md','docs/PROTOCOL.md','web/README.md'])
flow(s,[('BOOT once','Start'),('Speak normally','Live words appear'),('BOOT again','Finish'),('Wait briefly','Final text stays')],y=2.9,h=1.85)
shape(s,1.7,5.16,9.93,.91,'mint')
text(s,'“Remember to bring the prototype to tomorrow’s workshop.”',1.93,5.38,9.47,.53,26,'ink',True,PP_ALIGN.CENTER)
text(s,'Words can update as you speak. The app can stop recording too.',1.35,6.44,10.65,.38,20,'muted',False,PP_ALIGN.CENTER)

# 21 — Summaries privacy without implementation details.
s=slide('04 / Speak & use your words','Keep your transcript. Summarise if you want.','Your stopped recording stays available to read and copy.',notes='Left drawer contains raw conversations; right contains summaries/settings. Individual entries can be deleted; Copy copies the currently displayed text. Android and browser histories are separate. For optional summaries open Connect your API, choose DeepSeek or OpenAI, enter a personal key and review sharing consent. Clean BOOT-stop auto-summarizes when configured/enabled. Manual Summarize without settings opens setup. Results replace the main box, with a way to show original and return to summary. Local speech does not require an API key. Cloud summaries send transcript text to the provider; internet, provider fees and retention rules apply. Do not put real keys into presentation screenshots.',sources=['kit/APP.md','web/README.md','docs/AI.md'])
card(s,.8,2.86,5.69,2.87,'Your words','Left drawer: conversations\nCopy: displayed text\nDelete: individual entries',fill='mint',title_size=29,body_size=24)
card(s,6.83,2.86,5.69,2.87,'Optional AI summary','Right drawer: Connect your API\nChoose provider + your own key\nCompleted text can auto-summarise',title_size=28,body_size=22)
banner(s,'Local transcription needs no cloud key. Cloud summaries send TEXT to your chosen provider.',fill='amber',tone='amberink',size=19)

# 22 — Troubleshooting at beginner altitude.
s=slide('04 / Speak & use your words','If something is not working…','Check one layer at a time: board → Wi-Fi → app → model.',notes='Avoid promising that a queue-full error is a timeout or that r11 fixed all backpressure. A unique hotspot name prevents mix-ups, not wireless congestion. For genuine faults preserve complete serial lines for the instructor, without secrets. Firmware queue is finite. Only one Android/browser client can own the board and the local backend supports one active recording. Browser foreground policy differs from Android service. A new IP may be assigned after DHCP changes. Setup timing commands are described in the written guide.',sources=['kit/CONNECTION.md','docs/WORKSHOP.md'])
items=[('No setup hotspot','Finish the serial name + password prompts.'),('LED blinks / app cannot connect','Check Wi-Fi details and copy the latest recording IP.'),('Connected, but no words yet','Load the model, wait for readiness, then start speaking.'),('Web stops or reports a queue fault','Keep the page awake. Ask the instructor to check logs.')]
for i,(issue,fix) in enumerate(items):
    yy=2.76+i*.8
    shape(s,.82,yy,11.68,.66,'white' if i%2==0 else 'pale')
    text(s,issue,1.05,yy+.14,4.1,.43,20,'ink',True)
    text(s,fix,5.4,yy+.14,6.87,.47,20,'muted')
banner(s,'Next time: plug in → wait 3 seconds → open your app → connect → wait until ready.',size=19)

# 23 — A clear, hands-on finish.
s=slide('Try it yourself','Your first 15-second demo','Success = you can see, stop and copy your own words.',notes='Have participants pair their own board and computer/phone. Say the first phrase immediately after BOOT to check that opening words are retained, allowing model latency before display. Compare final text for useful meaning, not perfect punctuation. Finish and copy. Optional offline challenge: in Local mode with no cloud summary configured, remove WAN/internet connectivity while retaining local Wi-Fi; do not turn Wi-Fi off. Try another recording. This is a hands-on acceptance exercise, not a claim of completed hardware testing.',sources=['docs/WORKSHOP.md','docs/TESTING.md'])
shape(s,.85,2.87,11.6,1.4,'mint')
text(s,'“First words, one two three.\nToday I connected my Glyph and turned my voice into text.”',1.12,3.13,11.05,.94,29,'ink',True,PP_ALIGN.CENTER)
steps(s,[('Click BOOT → say the sentence → click BOOT again','Check that the opening words and ending are present.'),('Copy the result and find it in Conversations','Bonus: repeat in Local mode with internet off, but local Wi-Fi still on.')],y=4.81,gap=.84)

# 24 — Linked handoff and simple recap.
s=slide('Keep building','You made a voice-to-text pipeline.','Understand the parts. Connect your board. Let your words appear.',dark=True,notes='Close by asking: where does speech recognition run in your chosen route? Android: on the phone. Web: on the server computer. The microphone captures audio; the C6 captures/sends it. All resource buttons are clickable. The full guide is versioned with source; older release assets may have a different setup flow. Instructor should publish/share matching r11 assets before the event. This deck was prepared from current repository docs, not from new real-hardware verification.',sources=['docs/WORKSHOP.md','kit/FIRMWARE.md','installation/README.md','docs/TESTING.md'])
text(s,'MIC  →  GLYPH  →  LOCAL WI-FI  →  PHONE / COMPUTER  →  TEXT',.83,3.0,11.7,.69,27,'mint',True,PP_ALIGN.CENTER)
links=[('Full workshop guide',REPO+'/blob/main/docs/WORKSHOP.md'),('Web installation guide',REPO+'/blob/main/installation/README.md'),('Browser flash + setup',REPO+'/blob/main/kit/FIRMWARE.md')]
for i,(label,url) in enumerate(links):
    xx=.82+i*4.08
    shape(s,xx,4.54,3.71,.84,'teal')
    text(s,label+' ↗',xx+.18,4.8,3.35,.4,20,'white',True,PP_ALIGN.CENTER,link=url)
text(s,'PCB CUPID GLYPH VOICE',.86,6.05,11.6,.53,30,'white',True,PP_ALIGN.CENTER)
text(s,'Voicing your thoughts',.87,6.6,11.6,.32,20,'dim',False,PP_ALIGN.CENTER)


def validate():
    """Catch accidental off-slide objects and empty notes before packaging."""
    assert len(prs.slides) == 24
    for i,s in enumerate(prs.slides,1):
        assert s.notes_slide.notes_text_frame.text.strip(), f'No presenter notes: slide {i}'
        for obj in s.shapes:
            assert obj.left >= 0 and obj.top >= 0, f'Negative placement on {i}'
            assert obj.left+obj.width <= prs.slide_width+Inches(.02), f'Off right edge on {i}'
            assert obj.top+obj.height <= prs.slide_height+Inches(.02), f'Off bottom edge on {i}'
    text_all='\n'.join(obj.text for s in prs.slides for obj in s.shapes if obj.has_text_frame)
    for must_include in ['GPIO16','GPIO17','GPIO22','GPIO23','115200','0x0','ESP32-C6','http://192.168.4.1/',
                         'http://localhost:8765',r'installation\install.cmd','bash installation/install-macos.command']:
        assert must_include in text_all, must_include


if __name__ == '__main__':
    validate()
    prs.save(PPT)
    print(f'Created {PPT} ({len(prs.slides)} editable slides, with presenter notes)')
