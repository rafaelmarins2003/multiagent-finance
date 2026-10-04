.PHONY: all pdf clean
all: pdf

pdf:
	latexmk -pdf -interaction=nonstopmode -halt-on-error -file-line-error -outdir=build main.tex

clean:
	latexmk -C -outdir=build main.tex
