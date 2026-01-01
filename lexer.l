%{
#include <stdio.h>
%}

DIGIT   [0-9]
LETTER  [A-Za-z_]

%%
"if"        { printf("KEYWORD(if)\n"); }
"else"      { printf("KEYWORD(else)\n"); }
"repeat"    { printf("KEYWORD(repeat)\n"); }
{LETTER}({LETTER}|{DIGIT})*   { printf("IDENTIFIER(%s)\n", yytext); }
{DIGIT}+{LETTER}+   { printf("ERROR: Invalid identifier (%s)\n", yytext); }
{DIGIT}+                     { printf("NUMBER(%s)\n", yytext); }
">="|"=="|"<="|"!="|">"|"<"|"="|"+"|"-"|"*"|"/" { printf("OPERATOR(%s)\n", yytext); }
[ \t\n]+    ;  /* ignore whitespace */
.           { printf("INVALID(%s)\n", yytext); }
%%
int yywrap() { return 1; }
int main() { 
    printf("Azka sahar shaikh 22k-4493 BCS-7B\n");
    yylex(); 
    return 0; 
}

