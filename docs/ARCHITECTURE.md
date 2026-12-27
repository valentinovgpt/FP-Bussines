# Architecture

## Current implementation

FunPay Commerce OS ᮤ�ন� ������᪨� MVP, Telegram/FunPay worker � �����஢���� ����� ����� ����.

- `index.html` - ���ਭ� � ����樮���� ������.
- `styles.css` - ����⨢��� ���㠫쭠� ��⥬�.
- `app.js` - ��⠫��, 䨫����, ᮧ����� �������, ���ਪ� � �����쭮� ���ﭨ�.
- `app/telegram_bot.py` - Telegram-������� � ���������⨢�� ����ன��.
- `app/rates.py` - ��������� ����, ०��� formula/manual, �������� � persistence.
- `app/funpay_service.py` - ����祭�� ᮡ�⨩ FunPay � ��ࠢ�� ᮮ�饭�� ���㯠⥫�.
- `app/inventory.py` - �⮬�୮� �����쭮� �࠭���� � १�ࢨ஢���� ⮢��.
- `data/` - runtime-����� inventory � rates, ����� �� ������ ᮤ�ঠ�� ᥪ���.

## Product flow

���㯠⥫� �롨ࠥ� ⮢��, ᮧ���� ����� ������� ���㯪� � ����� ��� � ������ ����権. Telegram-���짮��⥫� ����砥� ����� �१ `/calc`. ��᫥ ������ FunPay-������ worker १�ࢨ��� ���室�騩 ⮢��, ��ࠢ��� ��� ���㯠⥫� � 㢥������ ����������஢.

## Next architecture step

��� production-��⮬�⨧�樨 �ॡ���� backend � ���ਧ�樥� �������楢, ��⠫����, ��������, ���⥦�묨 ᮡ��ﬨ, �뤠祩 ��஢�� ⮢�஢, audit log � �����묨 ��⥣��ﬨ. ��孮�����᪨� �⥪ backend - Python 3.12, aiogram 3 � FunPayAPI. Persistent database � API ���� �� ॠ��������.

## Change rule

��������� ���⥪���� �ॡ�� ���������� �⮣� ���㬥��, `docs/DECISIONS.md`, `docs/CHANGELOG.md` � �易���� �����.

