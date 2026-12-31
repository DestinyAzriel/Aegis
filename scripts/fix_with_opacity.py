import os
import re

lib_dir = r"d:\Aegis Al first data recovery system\aegis_forensic_desktop\lib"

pattern = re.compile(r'\.withOpacity\(')

count = 0
for root, _, files in os.walk(lib_dir):
    for f in files:
        if f.endswith(".dart"):
            path = os.path.join(root, f)
            with open(path, "r", encoding="utf-8") as file:
                content = file.read()
            if ".withOpacity(" in content:
                new_content = pattern.sub(".withValues(alpha: ", content)
                with open(path, "w", encoding="utf-8") as file:
                    file.write(new_content)
                occurrences = content.count(".withOpacity(")
                print(f"Replaced {occurrences} in {f}")
                count += occurrences

print(f"Total replaced: {count}")
