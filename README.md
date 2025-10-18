Это простой установщик Xray и телеграм бота под него.
## **УСТАНОВКА / INSTALL**
1. Всё что вам нужно это клонировать репозиторий (Я работал под **root**):

```
git clone https://github.com/D1mk0N-CarX/Xray-Telegram-Bot.git
```
2. Затем зайти в директория и присвоить доступ файлам:
 ```
cd Xray-Telegram-Bot
chmod +x "name file"
```
3. Отредактировать xray_bot.py скрипт, вставьте туда свой токен бота телеграмм *(BOT_TOKEN = )* и ID пользователя администратора *(ADMIN_ID = )*
```
nano xray_bot.py

```
4. Установите зависимости
```
apt update -y
pip install python-telegram-bot
pip install qrcode
```
5. Запустите скрипт установки
```
./install
```
Скрипт установит Xray-core, добавит .py скрипт в автозагрузку.

6. Отредактируйте файл config.json, который находится по пути /usr/local/etc/xray/config.json
```
nano config.json
```
7. Найдите там строчки "dest" и "serverNames" , замените адрес на свой домен, либо подходящий для VLESS домен зарубежом
8. Перезапустите Xray-Core, что бы изменения вступили в силу
```
systemctl restart xray
```
9. Готово

Скрипт установки Xray-Core взят с другого репозитория "https://github.com/ServerTechnologies/simple-xray-core"
Я же дополнил его телеграм ботом для удобства. 
