# DM + GX DUEL — รายงานการผสานโหมด Free-for-All

**สถานะ: งานพัฒนาเอนจินและทดสอบบน Linux ยังไม่ใช่ APK ที่ติดตั้งเล่นได้**

## สิ่งที่ทดสอบแล้วจริง
- Core EDOPro ต้นฉบับที่ผู้ใช้อัปโหลด ตรงกับ public commit
  `e7f3e9b461c09c1aca63a291883bb33ac21d6f58` (ตรวจเทียบซอร์สส่วนสำคัญ)
- งาน refactor 2 ชุดใน branch `ffa-native-stage4`: ทดสอบ topology 1,103 assertions
  และทดสอบ Core จริงใน MR5, GOAT และ Tag แบบ fixture 4 เทิร์นต่อโหมด
  ผล transcript ของ core เดิมและที่แก้ตรงกันทุกไบต์
  https://github.com/OGC52HZ/ygo-duel-th/actions/runs/50466122181
- ซอร์ส FFA แบบ open-source จาก DuelingDomain/dueling-domain-engine,
  commit `1e6940f98bc866483bb5dc6dabf7648849ac97e8` (AGPL),
  base core `efc21aa433b88cd35b7c37db4072a35c58d9d435`,
  Lua `75ea9ccbea7c4886f30da147fb67b693b2624c26`.
  คอมไพล์แพตช์ 110 ชุดและรัน native FFA 3/4 คนจริง:
  เด็คทดสอบ 40 ใบต่อคน, 8,000 LP, มือเริ่มต้น 5 ใบ,
  เทิร์นหมุนและตัดผู้ยอมแพ้โดยผู้เล่นที่เหลือยังเล่นได้
  https://github.com/OGC52HZ/ygo-duel-th/actions/runs/50466606214
- ทดสอบเพิ่มเติม direct attack จริง: ทั้ง FFA 3/4 คนเลือกฝ่ายที่จะโจมตีได้
  และเฉพาะเป้าหมายถูกลด LP จาก 8,000 เป็น 7,000; ผู้เล่นคนอื่นยังมี 8,000 LP
  https://github.com/OGC52HZ/ygo-duel-th/actions/runs/50467181849
- พอร์ตแพตช์ FFA ทั้ง 110 ชุดไปยัง exact source ของผู้ใช้ได้ในแง่ git apply
  โดยแก้ context/API ใน 7 แพตช์ แต่ build **ไม่ผ่าน** เพราะ activated_lock.h
  วิเคราะห์ bytecode ภายใน Lua 5.3 ส่วน core ผู้ใช้ใช้ Lua ใหม่กว่า
  https://github.com/OGC52HZ/ygo-duel-th/actions/runs/50466982000
  ยังไม่ผ่านการทดสอบ FFA บน core รุ่นของผู้ใช้ และห้ามนำมาแทน lib เดิม

## สถาปัตยกรรมที่จะรักษาการทำงานเดิม
1. ให้โหมดเดิม 1v1, Tag, AI, Replay ใช้ original EDOPro core และโปรโตคอลเดิม
   ไม่ทับไลบรารีเดิม และไม่ส่ง FFA rooms ไป legacy servers
2. แยก FFA engine และ Lua ของมันใน APK ทดสอบแยก package/storage
   ซอฟต์แวร์ต้องเลือก engine จาก room capability ก่อนสร้าง duel
   (ยังไม่ได้ implement ใน Android client)
3. เพิ่ม host/client protocol version ใหม่สำหรับ FFA เท่านั้น
   จำนวน seats=3/4, 4 hand/field/LP views, explicit seat id,
   per-seat private information, response routing, elimination, reconnect
4. สร้าง UI สนามสำหรับ 3/4 คนที่แยกแต่ละฝ่าย
   ใช้ asset ที่ผู้ใช้มีในเครื่อง ไม่เผยแพร่ asset เดิมขึ้น GitHub
5. FFA ต้องใช้ card script overlay ที่ออกแบบสำหรับหลายฝ่าย และทดสอบ
   การ์ดเอฟเฟกต์ที่เลือกคู่ต่อสู้, chain, การโจมตี, เคลื่อนย้ายการ์ด,
   คลังการ์ด/เด็คไทย และการดวลจากต่างเครือข่าย
6. ทดสอบบน Android จริง โหมดเดิมและโหมดใหม่, network, ABI, package isolation
   ก่อนออก APK ให้ติดตั้ง; ห้าม overwrite data ของผู้ใช้

## กติกาเดียวกับที่ตกลง
- Main Deck 40–60, Extra 0–15, Side 0–15, LP 8,000, เริ่ม 5 ใบ
- Master Rule 2020, 3/4 ผู้เล่นคนละฝ่าย, ไม่รวม LP
- กติกาการโจมตีเทิร์นแรกและเอฟเฟกต์ที่ระบุคู่ต่อสู้ต้องกำหนดและยืนยันเพิ่มเติม
- เครือข่ายข้ามอินเทอร์เน็ตต้องใช้ direct connection ที่เข้าถึงได้
  หรือ VPN/relay แบบฟรีภายใต้โควตาที่ตรวจสอบจริง ไม่มีการเปิด billing
  ยังไม่ทดสอบข้ามเครือข่ายบนอุปกรณ์จริง

## การติดตั้ง
ไม่มีไฟล์สำหรับวางทับ EDOPro ในขั้นตอนนี้
Network Lab APK v0.1 เป็นแค่ต้นแบบเครือข่าย ไม่ใช่เกมดวลการ์ด
ห้ามคัดลอก libocgcore, libEDOProClient, config หรือ expansions
จากการทดลองนี้ลงเกมจริง
