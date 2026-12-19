// Stream length-prefixed mono float32 hits to the catalogue tests and gallery.
#include <cstdio>
#include <vector>
#include <memory>
#include "drms_source.h"

int main(int argc,char** argv) {
  if(argc==1) {
    for(auto& r:drms::kRecipes)
      std::printf("%s\t%d\t%s\t%s\t%d:%d\t%s\n", r.name,int(r.type),r.knob_a.axis,
                  r.knob_b.axis,int(r.kind),int(r.model),drms::ThirdName(r));
    return 0;
  }
  int id;
  drms::StrikeInput p;
  p.morph=std::strcmp(argv[1],"morph")==0;
  while(std::scanf("%d%f%f%f%f%f%f%f",&id,&p.knob_a,&p.knob_b,&p.tune,&p.decay,
                   &p.pitch_env,&p.pitch_decay_ms,&p.knob_c)==8) {
    if(id<0 || id>=drms::kNumRecipes) return 2;
    auto engine=std::make_unique<drms::Engine>();
    engine->Strike(drms::kRecipes[id],p);
    std::vector<float> x;
    while(!engine->Silent() && x.size()<441000) {
      x.resize(x.size()+drms::kBlockSamples);
      engine->RenderBlock(x.data()+x.size()-drms::kBlockSamples);
    }
    const int32_t n=engine->Silent()?int32_t(x.size()):-1;
    if(std::fwrite(&n,sizeof(n),1,stdout)!=1) return 3;
    if(n>0 && std::fwrite(x.data(),sizeof(float),n,stdout)!=size_t(n)) return 4;
    std::fflush(stdout);
  }
}
