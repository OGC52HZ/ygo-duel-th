#pragma once
#include <string>
#include <stdexcept>
#include "text_types.h"
namespace epro {inline path_string format(path_stringview f,path_stringview a){if(f!="{}.yrpX")throw std::runtime_error("unexpected path format");return path_string(a)+".yrpX";} inline path_string format(path_stringview f,path_stringview a,path_stringview b){if(f!="{}/{}")throw std::runtime_error("unexpected path format");return path_string(a)+"/"+path_string(b);}}
