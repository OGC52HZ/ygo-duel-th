#pragma once
#include <filesystem>
#include "text_types.h"
namespace ygo {struct Utils { static epro::path_string NormalizePath(epro::path_stringview s,bool=true){return std::filesystem::path(s).lexically_normal().string();} static bool FileDelete(epro::path_stringview p){return std::filesystem::remove(std::filesystem::path(p));} static bool FileMove(epro::path_stringview a,epro::path_stringview b){std::error_code e;std::filesystem::rename(std::filesystem::path(a),std::filesystem::path(b),e);return !e;}};}
