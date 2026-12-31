with open(r'aegis_forensic_desktop\lib\services\api_service.dart', 'r', encoding='utf-8') as f:
    text = f.read()

text = text.replace('print("ERROR:', 'debugPrint("ERROR:')
text = text.replace('print("VERIFY_ERR:', 'debugPrint("VERIFY_ERR:')
text = text.replace('print("VERIFY_AUDIT_ERR:', 'debugPrint("VERIFY_AUDIT_ERR:')
text = text.replace('print("ADD_AUDIT_NOTE_ERR:', 'debugPrint("ADD_AUDIT_NOTE_ERR:')
text = text.replace('} catch (e) {}', '} catch (_) {\n      // Silently fall back\n    }')

with open(r'aegis_forensic_desktop\lib\services\api_service.dart', 'w', encoding='utf-8') as f:
    f.write(text)
print('Updated api_service.dart')
