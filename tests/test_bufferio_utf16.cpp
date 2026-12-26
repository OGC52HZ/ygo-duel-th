#include "bufferio.h"
#include <array>
#include <cassert>
#include <iostream>
#include <string>
#include <iomanip>

static void verify(const uint16_t* input, const std::wstring& expected, const char* label) {
    std::array<wchar_t,32> out{};
    const int n=BufferIO::DecodeUTF16(input,out.data(),out.size());
    assert(n==static_cast<int>(expected.size()+1));
    assert(std::wstring(out.data())==expected);
    std::array<uint16_t,32> round{};
    const int m=BufferIO::EncodeUTF16(expected,round.data(),round.size());
    size_t words=0;while(input[words])++words;
    assert(m==static_cast<int>(words+1));
    for(size_t i=0;i<=words;++i)assert(round[i]==input[i]);
    std::cout<<"PASS "<<label<<" UTF16 words="<<words
             <<" decoded wchar units="<<expected.size()<<"\n";
}
int main() {
    const uint16_t ascii[]={0x41,0x42,0x43,0};
    const uint16_t thai[]={0x0e44,0x0e17,0x0e22,0};
    const uint16_t mixed[]={0x41,0x0e44,0x0e17,0x0e22,0xd83d,0xde00,0};
    const uint16_t empty[]={0};
    const uint16_t early[]={0x41,0,0x42,0};
    verify(ascii,L"ABC","ASCII");
    verify(thai,L"\u0e44\u0e17\u0e22","Thai");
    verify(mixed,L"A\u0e44\u0e17\u0e22\U0001f600","Thai+supplementary");
    verify(empty,L"","empty");
    verify(early,L"A","early NUL");
    std::array<wchar_t,2> tiny{99,99};
    assert(BufferIO::DecodeUTF16(ascii,tiny.data(),tiny.size())==2);
    assert(tiny[0]==L'A'&&tiny[1]==0);
    std::array<wchar_t,1> one{99};
    assert(BufferIO::DecodeUTF16(ascii,one.data(),one.size())==1&&one[0]==0);
    auto utf8=BufferIO::EncodeUTF8(L"A\u0e44\u0e17\u0e22\U0001f600");
    assert(utf8==u8"A\u0e44\u0e17\u0e22\U0001f600");
    assert(BufferIO::DecodeUTF8(utf8)==L"A\u0e44\u0e17\u0e22\U0001f600");
    std::cout<<"PASS bounded output and exact UTF8 roundtrip\n";
#ifdef DMGX_NEW_TRAITS
    constexpr uint16_t a[]={1,2,0};
    constexpr uint16_t b[]={1,3,0};
    static_assert(epro::utf16_codeunit_traits::length(a)==2);
    static_assert(epro::utf16_codeunit_traits::compare(a,b,2)==-1);
    static_assert(epro::utf16_codeunit_traits::find(a,2,2)==a+1);
#endif
}
