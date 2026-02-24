#! /bin/bash

#%
#% usage: $ME [--reset] <dir>...
#%

source "$(dirname "$BASH_SOURCE")/common.sh" || exit 1

CalcDpi()
{
	! grep -Pox 'bom_dpi_forced=\K\d+' info.ini || return

	local x_all=0
	local y_all=0
	local n_all=0
	while read x y; do
		((x_all=x_all+x))
		((y_all=y_all+y))
		((n_all=n_all+1))
	done < <(tail -n+3 tmp_bom_images.txt | grep -v smask | sed -r 's/ +/\t/g' | cut -f 14-15)

	((x_all=x_all/n_all))
	((y_all=y_all/n_all))

	if [[ "$n_all" -gt 10 ]]; then
		if [[ "$x_all" -ge 90 && "$x_all" -le 110 ]]; then
			x_all=100
		elif [[ "$x_all" -ge 140 && "$x_all" -le 160 ]]; then
			x_all=150
		elif [[ "$x_all" -ge 190 && "$x_all" -le 210 ]]; then
			x_all=200
		elif [[ "$x_all" -ge 275 && "$x_all" -le 310 ]]; then
			x_all=300
		elif [[ "$x_all" -ge 860 && "$x_all" -le 940 ]]; then
			x_all=900
		else
			Die "unexpected x dpi '$x_all', use bom_dpi_forced or update script"
		fi

		if [[ "$y_all" -ge 90 && "$y_all" -le 110 ]]; then
			y_all=100
		elif [[ "$y_all" -ge 140 && "$y_all" -le 160 ]]; then
			y_all=150
		elif [[ "$y_all" -ge 190 && "$y_all" -le 210 ]]; then
			y_all=200
		elif [[ "$y_all" -ge 275 && "$y_all" -le 310 ]]; then
			y_all=300
		elif [[ "$y_all" -ge 860 && "$y_all" -le 940 ]]; then
			y_all=900
		else
			Die "unexpected y dpi '$y_all', use bom_dpi_forced or update script"
		fi
	fi

	[[ "$(((x_all+5)/10))" -eq "$(((y_all+5)/10))" ]] || Die "x/y dpi mismatch: $x_all vs $y_all"
	echo "$x_all"
}

Update()
{
	if grep -qx 'bom=n/a' info.ini; then
		printf "%-10s ...n/a\n" ""
		return
	fi

	local pdf="$(grep -Po "^bom=\K[^[]+" info.ini)"
	local first="$(grep -Po "^bom=.+\[\K\d+" info.ini)"
	local last="$(grep -Po "^bom=.+?\K\d+(?=\])" info.ini)"
	local extra_args="$(grep -Po "^bom=.+?\]\K.*" info.ini)"
	if [[ "$first" -eq "$last" ]]; then
		printf "%-10s " "[$first]"
	else
		printf "%-10s " "[$first-$last]"
	fi
	printf "..."

	if [[ -d bom ]]; then
		if [[ "$RESET" -eq 0 ]]; then
			echo skipped
			return
		fi
		rm -rf bom
	fi

	mkdir bom

	pdfimages -f $first -l $last -list "$pdf" | tr -d '\r' > tmp_bom_images.txt

	if grep -qx 'pieces_extracted=n/a' info.ini && ! grep -qx 'bom_force_export=1' info.ini; then
		for p in $(seq $first $last); do
			p_padded="$(printf "%0${#last}d" "$p")"
			pdfimages -f $p -l $p "$pdf" ${extra_args:--all} "bom/p$p_padded-ext"
		done

		local total_ini="$(grep -Pox 'bom_num_pages_override=\K\d+' info.ini || echo $((last-first+1)))"
		local total_extracted="$(ls bom/p* | wc -l)"
		[[ "$total_ini" -eq "$total_extracted" ]] || Die "total_ini != total_extracted ($total_ini != $total_extracted)"

	else
		local bom_dpi="$(CalcDpi)"
		[[ "$bom_dpi" -gt 0 ]] || Die "failed to calc DPI"

		for p in $(seq $first $last); do
			p_padded="$(printf "%0${#last}d" "$p")"
			pdftoppm -f $p -l $p -singlefile -r $bom_dpi -jpeg -jpegopt progressive=y,optimize=y $extra_args "$pdf" "bom/p$p_padded-${bom_dpi}dpi"
		done
	fi

	mv tmp_bom_images.txt bom/images.txt

	echo OK
}

RESET=0

while [[ $# -gt 0 ]]; do
	case "$1" in
		--reset)
			RESET=1
			shift
			;;
		-*)
			ProcessCommonArgs "$@" && { shift; break; } || shift
			;;
		*)
			break
			;;
	esac
done

[[ $# -gt 0 ]] || Die -h "no directories provided"

which pdfimages pdftoppm > /dev/null

for DIR in "$@"; do
	pushd "$DIR" > /dev/null
	printf ":: %-10s " "$DIR"

	Update

	popd > /dev/null
done
