#!/bin/sh
# Rebuild the astah file and the pictures. Edits made by hand in astah are lost, so keep
# model.txt / layout.txt up to date instead, or stop using this script after editing by hand.
cd "$(dirname "$0")" || exit 1
A="/Applications/astah professional"
CP="$A/astah professional.app/Contents/Java/astah-api.jar:$A/astah professional.app/Contents/Java/astah-pro.jar"
OUT=G2-1_UML.asta
T=$(mktemp -d)
java -cp "$CP" BuildClassDiagrams.java model.txt layout.txt "$T/$OUT" 2>&1 | grep -v INFO
[ -f "$T/$OUT" ] || exit 1
cp "$T/$OUT" . && sh "$A/astah-command.sh" -image all -f "$T/$OUT" -t png -o "$T/img" >/dev/null 2>&1
find "$T/img" -name '*.png' -exec cp {} . \;
rm -rf "$T"
