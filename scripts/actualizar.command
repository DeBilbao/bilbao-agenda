#!/usr/bin/env bash
# Doble clic en el Finder de macOS para actualizar la agenda.
"$(dirname "$0")/actualizar.sh" "$@"
status=$?
echo
read -r -p "Pulsa Intro para cerrar esta ventana… " _
exit $status
