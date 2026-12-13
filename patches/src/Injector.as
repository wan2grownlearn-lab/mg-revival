package org.swiftsuspenders
{
   import flash.system.ApplicationDomain;
   import flash.utils.Dictionary;
   import flash.utils.describeType;
   import flash.utils.getDefinitionByName;
   import flash.utils.getQualifiedClassName;
   import org.swiftsuspenders.injectionpoints.ConstructorInjectionPoint;
   import org.swiftsuspenders.injectionpoints.InjectionPoint;
   import org.swiftsuspenders.injectionpoints.MethodInjectionPoint;
   import org.swiftsuspenders.injectionpoints.NoParamsConstructorInjectionPoint;
   import org.swiftsuspenders.injectionpoints.PostConstructInjectionPoint;
   import org.swiftsuspenders.injectionpoints.PropertyInjectionPoint;
   import org.swiftsuspenders.injectionresults.InjectClassResult;
   import org.swiftsuspenders.injectionresults.InjectOtherRuleResult;
   import org.swiftsuspenders.injectionresults.InjectSingletonResult;
   import org.swiftsuspenders.injectionresults.InjectValueResult;
   
   public class Injector
   {
      
      private var m_parentInjector:Injector;
      
      private var m_applicationDomain:ApplicationDomain;
      
      private var m_mappings:Dictionary;
      
      private var m_injectionPointLists:Dictionary;
      
      private var m_constructorInjectionPoints:Dictionary;
      
      private var m_attendedToInjectees:Dictionary;
      
      private var m_xmlMetadata:XML;
      
      public function Injector(param1:XML = null)
      {
         super();
         this.m_mappings = new Dictionary();
         this.m_injectionPointLists = new Dictionary();
         this.m_constructorInjectionPoints = new Dictionary();
         this.m_attendedToInjectees = new Dictionary(true);
         this.m_xmlMetadata = param1;
      }
      
      public function mapValue(param1:Class, param2:Object, param3:String = "") : *
      {
         var _loc4_:InjectionConfig = this.getMapping(param1,param3);
         _loc4_.setResult(new InjectValueResult(param2));
         return _loc4_;
      }
      
      public function mapClass(param1:Class, param2:Class, param3:String = "") : *
      {
         var _loc4_:InjectionConfig = this.getMapping(param1,param3);
         _loc4_.setResult(new InjectClassResult(param2));
         return _loc4_;
      }
      
      public function mapSingleton(param1:Class, param2:String = "") : *
      {
         return this.mapSingletonOf(param1,param1,param2);
      }
      
      public function mapSingletonOf(param1:Class, param2:Class, param3:String = "") : *
      {
         var _loc4_:InjectionConfig = this.getMapping(param1,param3);
         _loc4_.setResult(new InjectSingletonResult(param2));
         return _loc4_;
      }
      
      public function mapRule(param1:Class, param2:*, param3:String = "") : *
      {
         var _loc4_:InjectionConfig = this.getMapping(param1,param3);
         _loc4_.setResult(new InjectOtherRuleResult(param2));
         return param2;
      }
      
      public function getMapping(param1:Class, param2:String = "") : InjectionConfig
      {
         var _loc3_:String = getQualifiedClassName(param1);
         var _loc4_:InjectionConfig = this.m_mappings[_loc3_ + "#" + param2];
         if(!_loc4_)
         {
            _loc4_ = this.m_mappings[_loc3_ + "#" + param2] = new InjectionConfig(param1,param2);
         }
         return _loc4_;
      }
      
      public function injectInto(param1:Object) : void
      {
         var _loc2_:Array = null;
         var _loc6_:InjectionPoint = null;
         // PATCH (Ruffle): this guard remembered every object ever injected (each command, mediator and
         // view) in a weak-keyed Dictionary. Ruffle never frees weak keys, so it kept every old screen and its
         // assets alive and the game got slower with each battle. Objects are only injected once anyway.
         var _loc3_:Class = getConstructor(param1);
         _loc2_ = this.m_injectionPointLists[_loc3_] || this.getInjectionPoints(_loc3_);
         var _loc4_:int = int(_loc2_.length);
         var _loc5_:int = 0;
         while(_loc5_ < _loc4_)
         {
            _loc6_ = _loc2_[_loc5_];
            _loc6_.applyInjection(param1,this);
            _loc5_++;
         }
      }
      
      public function instantiate(param1:Class) : *
      {
         var _loc2_:InjectionPoint = this.m_constructorInjectionPoints[param1];
         if(!_loc2_)
         {
            this.getInjectionPoints(param1);
            _loc2_ = this.m_constructorInjectionPoints[param1];
         }
         var _loc3_:* = _loc2_.applyInjection(param1,this);
         this.injectInto(_loc3_);
         return _loc3_;
      }
      
      public function unmap(param1:Class, param2:String = "") : void
      {
         var _loc3_:InjectionConfig = this.getConfigurationForRequest(param1,param2);
         if(!_loc3_)
         {
            throw new InjectorError("Error while removing an injector mapping: " + "No mapping defined for class " + getQualifiedClassName(param1) + ", named \"" + param2 + "\"");
         }
         _loc3_.setResult(null);
      }
      
      public function hasMapping(param1:Class, param2:String = "") : Boolean
      {
         var _loc3_:InjectionConfig = this.getConfigurationForRequest(param1,param2);
         if(!_loc3_)
         {
            return false;
         }
         return _loc3_.hasResponse(this);
      }
      
      public function getInstance(param1:Class, param2:String = "") : *
      {
         var _loc3_:InjectionConfig = this.getConfigurationForRequest(param1,param2);
         if(!_loc3_ || !_loc3_.hasResponse(this))
         {
            throw new InjectorError("Error while getting mapping response: " + "No mapping defined for class " + getQualifiedClassName(param1) + ", named \"" + param2 + "\"");
         }
         return _loc3_.getResponse(this);
      }
      
      public function createChildInjector(param1:ApplicationDomain = null) : Injector
      {
         var _loc2_:Injector = new Injector();
         _loc2_.setApplicationDomain(param1);
         _loc2_.setParentInjector(this);
         return _loc2_;
      }
      
      public function setApplicationDomain(param1:ApplicationDomain) : void
      {
         this.m_applicationDomain = param1;
      }
      
      public function getApplicationDomain() : ApplicationDomain
      {
         return this.m_applicationDomain ? this.m_applicationDomain : ApplicationDomain.currentDomain;
      }
      
      public function setParentInjector(param1:Injector) : void
      {
         if(Boolean(this.m_parentInjector) && !param1)
         {
            this.m_attendedToInjectees = new Dictionary(true);
         }
         this.m_parentInjector = param1;
         if(param1)
         {
            this.m_attendedToInjectees = param1.attendedToInjectees;
         }
      }
      
      public function getParentInjector() : Injector
      {
         return this.m_parentInjector;
      }
      
      internal function getAncestorMapping(param1:Class, param2:String = null) : InjectionConfig
      {
         var _loc4_:InjectionConfig = null;
         var _loc3_:Injector = this.m_parentInjector;
         while(_loc3_)
         {
            _loc4_ = _loc3_.getConfigurationForRequest(param1,param2,false);
            if((Boolean(_loc4_)) && _loc4_.hasOwnResponse())
            {
               return _loc4_;
            }
            _loc3_ = _loc3_.getParentInjector();
         }
         return null;
      }
      
      internal function get attendedToInjectees() : Dictionary
      {
         return this.m_attendedToInjectees;
      }
      
      private function getInjectionPoints(param1:Class) : Array
      {
         var node:XML = null;
         var injectionPoint:InjectionPoint = null;
         var postConstructMethodPoints:Array = null;
         var clazz:Class = param1;
         var description:XML = describeType(clazz);
         var injectionPoints:Array = [];
         this.m_injectionPointLists[clazz] = injectionPoints;
         this.m_injectionPointLists[description.@name.toString()] = injectionPoints;
         if(this.m_xmlMetadata)
         {
            this.createInjectionPointsFromConfigXML(description);
            this.addParentInjectionPoints(description,injectionPoints);
         }
         node = description.factory.constructor[0];
         if(node)
         {
            this.m_constructorInjectionPoints[clazz] = new ConstructorInjectionPoint(node,clazz,this);
         }
         else
         {
            this.m_constructorInjectionPoints[clazz] = new NoParamsConstructorInjectionPoint();
         }
         for each(node in description.factory.*.(name() == "variable" || name() == "accessor").metadata.(@name == "Inject"))
         {
            injectionPoint = new PropertyInjectionPoint(node,this);
            injectionPoints.push(injectionPoint);
         }
         for each(node in description.factory.method.metadata.(@name == "Inject"))
         {
            injectionPoint = new MethodInjectionPoint(node,this);
            injectionPoints.push(injectionPoint);
         }
         postConstructMethodPoints = [];
         for each(node in description.factory.method.metadata.(@name == "PostConstruct"))
         {
            injectionPoint = new PostConstructInjectionPoint(node,this);
            postConstructMethodPoints.push(injectionPoint);
         }
         if(postConstructMethodPoints.length > 0)
         {
            postConstructMethodPoints.sortOn("order",Array.NUMERIC);
            injectionPoints.push.apply(injectionPoints,postConstructMethodPoints);
         }
         return injectionPoints;
      }
      
      private function getConfigurationForRequest(param1:Class, param2:String, param3:Boolean = true) : InjectionConfig
      {
         var _loc4_:String = getQualifiedClassName(param1);
         var _loc5_:InjectionConfig = this.m_mappings[_loc4_ + "#" + param2];
         if(Boolean(!_loc5_ && param3) && Boolean(this.m_parentInjector) && this.m_parentInjector.hasMapping(param1,param2))
         {
            _loc5_ = this.getAncestorMapping(param1,param2);
         }
         return _loc5_;
      }
      
      private function createInjectionPointsFromConfigXML(param1:XML) : void
      {
         var node:XML = null;
         var className:String = null;
         var metaNode:XML = null;
         var typeNode:XML = null;
         var arg:XML = null;
         var description:XML = param1;
         for each(node in description..metadata.(@name == "Inject" || @name == "PostConstruct"))
         {
            delete node.parent().metadata.(@name == "Inject" || @name == "PostConstruct")[0];
         }
         className = description.factory.@type;
         for each(node in this.m_xmlMetadata.type.(@name == className).children())
         {
            metaNode = <metadata/>;
            if(node.name() == "postconstruct")
            {
               metaNode.@name = "PostConstruct";
               if(node.@order.length())
               {
                  metaNode.appendChild(<arg key='order' value={node.@order}/>);
               }
            }
            else
            {
               metaNode.@name = "Inject";
               if(node.@injectionname.length())
               {
                  metaNode.appendChild(<arg key='name' value={node.@injectionname}/>);
               }
               for each(arg in node.arg)
               {
                  metaNode.appendChild(<arg key='name' value={arg.@injectionname}/>);
               }
            }
            if(node.name() == "constructor")
            {
               typeNode = description.factory[0];
            }
            else
            {
               typeNode = description.factory.*.(attribute("name") == node.@name)[0];
               if(!typeNode)
               {
                  throw new InjectorError("Error in XML configuration: Class \"" + className + "\" doesn\'t contain the instance member \"" + node.@name + "\"");
               }
            }
            typeNode.appendChild(metaNode);
         }
      }
      
      private function addParentInjectionPoints(param1:XML, param2:Array) : void
      {
         var _loc3_:String = param1.factory.extendsClass.@type[0];
         if(!_loc3_)
         {
            return;
         }
         var _loc4_:Array = this.m_injectionPointLists[_loc3_] || this.getInjectionPoints(Class(getDefinitionByName(_loc3_)));
         param2.push.apply(param2,_loc4_);
      }
   }
}

