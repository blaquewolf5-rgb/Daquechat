[app]
title = Blaque Chat
package.name = blaquechat
package.domain = org.blaque
source.dir = .
source.include_exts = py,png,jpg,kv,atlas
requirements = python3,kivy,requests,urllib3,chardet,idna,certifi,pyjnius,android
version = 1.0
android.permissions = INTERNET, READ_EXTERNAL_STORAGE, WRITE_EXTERNAL_STORAGE, ACCESS_NETWORK_STATE
android.entrypoint = org.kivy.android.PythonActivity
android.apptheme = "@android:style/Theme.NoTitleBar"
