# FunPay Commerce OS

�������� �஥�� ���� �������楢 ��� ���ਭ� ��஢�� ⮢�஢ � ��⮬�⨧�樨 �뤠�.

���, ����� � ����� �࠭���� � �⮬ GitHub-९����ਨ. �ࠢ��� ᮢ���⭮� ࠡ��� ���ᠭ� � `docs/COLLABORATION.md`, � ���न���� ����⮢ - � `docs/AGENT_COORDINATION.md`.

## �� 㦥 ࠡ�⠥�

- ����⨢��� ���ਭ� � demo-������ ������� � `index.html`, `styles.css` � `app.js`;
- Telegram/FunPay-�ࢨ� � `app/`;
- �����쭮� �࠭���� ⮢�஢ � `data/inventory.json`;
- �������� ���� � ����������� `100-999`, `1 000-4 999`, `5 000-9 999`, `10 000-29 999`, `30 000-49 999` � `50 000+`;
- ��筮� � ����� ०�� ����, �������� � ����� ���४�஢�� ?5 RUB;
- ��⮬���᪨� Python-���� � CI.

## ������� Telegram

- `/calc <�㬬�> [����]` - ������� �����;
- `/rates` - �������� ��⨢�� ��������� � ����ன��;
- `/setmode formula|manual` - ����� ०��, ⮫쪮 ��� �����������;
- `/setcoefficient <����> <���祭��>` - �������� �����樥��;
- `/setcourse <����> <���祭��>` - ������ ��筮� ����;
- `/setmarkup <����> <���祭��>` - ������ ��������.

���� ���������� ����᫥�� �������� `/rates`. ����ன�� ��࠭����� � `data/rates.json`.

## �����

1. �������� `.env.example` � `.env`.
2. �������� `TELEGRAM_BOT_TOKEN`, `FUNPAY_GOLDEN_KEY` � `TELEGRAM_ADMIN_IDS`.
3. ��⠭���� ����ᨬ��� �� `requirements.txt`.
4. ������� `python -m app`.

��⥣��� Cardinal � ������ ����஫� ��⭮� ��⮢뤠� ��室���� � `funpay-cardinal/`. �������� �� ��⠭���� ���ᠭ� � `funpay-cardinal/INTEGRATION.md`.

